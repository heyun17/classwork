#!/usr/bin/env bash
# A07 Import 실습용: AWS CLI로만 인프라 생성 후 SSM 접속
set -Eeuo pipefail
export AWS_DEFAULT_REGION=ap-northeast-2 AWS_REGION=ap-northeast-2 AWS_PAGER="" AWS_CLI_AUTO_PROMPT=off
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
IDS=import-resources.env
trap 'echo "오류: ${LINENO}행. 이미 생성된 리소스는 남아 있을 수 있습니다. $IDS 파일을 확인하세요." >&2' ERR
save_id() { printf '%s=%q\n' "$1" "$2" >> "$IDS"; }
if [[ -e "$IDS" ]]; then
  echo "$IDS 파일이 이미 있습니다. 중복 생성을 막기 위해 종료합니다." >&2
  exit 1
fi
command -v aws >/dev/null || { echo 'AWS CLI를 먼저 설치하세요.'; exit 1; }
aws sts get-caller-identity
# 접속 도구를 리소스 생성 전에 준비하여 설치 실패 시 과금을 방지합니다.
if ! command -v session-manager-plugin >/dev/null; then
  echo '[준비] Session Manager Plugin 설치'
  case "$(uname -m)" in
    x86_64) arch=ubuntu_64bit ;;
    aarch64|arm64) arch=ubuntu_arm64 ;;
    *) echo '지원되지 않는 CPU 아키텍처입니다.'; exit 1 ;;
  esac
  tmp=$(mktemp -d)
  curl -fLSs "https://s3.amazonaws.com/session-manager-downloads/plugin/latest/${arch}/session-manager-plugin.deb" -o "$tmp/session-manager-plugin.deb"
  sudo dpkg -i "$tmp/session-manager-plugin.deb"
  rm -rf "$tmp"
fi
session-manager-plugin --version
# 고정 이름 충돌 방지: IAM 이름은 실행별로 고유하게 지정
SUFFIX="$(date +%s)-$$"
ROLE="import-ssm-role-$SUFFIX"
PROFILE="import-ssm-profile-$SUFFIX"
printf '# AWS Import 실습 리소스 ID (서울 리전)\n' > "$IDS"
save_id AWS_DEFAULT_REGION "$AWS_DEFAULT_REGION"

echo '[1/10] VPC 생성'
VPC_ID=$(aws ec2 create-vpc --cidr-block 10.90.0.0/16 --tag-specifications 'ResourceType=vpc,Tags=[{Key=Name,Value=import-vpc}]' --query Vpc.VpcId --output text)
save_id VPC_ID "$VPC_ID"
aws ec2 wait vpc-available --vpc-ids "$VPC_ID"
aws ec2 modify-vpc-attribute --vpc-id "$VPC_ID" --enable-dns-support Value=true
aws ec2 modify-vpc-attribute --vpc-id "$VPC_ID" --enable-dns-hostnames Value=true

echo '[2/10] 서브넷 생성'
SUBNET_ID=$(aws ec2 create-subnet --vpc-id "$VPC_ID" --cidr-block 10.90.1.0/24 --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=import-public}]' --query Subnet.SubnetId --output text)
save_id SUBNET_ID "$SUBNET_ID"
aws ec2 wait subnet-available --subnet-ids "$SUBNET_ID"

echo '[3/10] Internet Gateway 생성 및 연결'
IGW_ID=$(aws ec2 create-internet-gateway --tag-specifications 'ResourceType=internet-gateway,Tags=[{Key=Name,Value=import-igw}]' --query InternetGateway.InternetGatewayId --output text)
save_id IGW_ID "$IGW_ID"
aws ec2 attach-internet-gateway --internet-gateway-id "$IGW_ID" --vpc-id "$VPC_ID"

echo '[4/10] 라우팅 테이블 생성 및 연결'
RT_ID=$(aws ec2 create-route-table --vpc-id "$VPC_ID" --tag-specifications 'ResourceType=route-table,Tags=[{Key=Name,Value=import-public-rt}]' --query RouteTable.RouteTableId --output text)
save_id RT_ID "$RT_ID"
aws ec2 create-route --route-table-id "$RT_ID" --destination-cidr-block 0.0.0.0/0 --gateway-id "$IGW_ID"
RT_ASSOC_ID=$(aws ec2 associate-route-table --subnet-id "$SUBNET_ID" --route-table-id "$RT_ID" --query AssociationId --output text)
save_id RT_ASSOC_ID "$RT_ASSOC_ID"

echo '[5/10] 보안 그룹 생성 (인바운드 없음)'
SG_ID=$(aws ec2 create-security-group --group-name import-ssm-sg --description 'SSM access only' --vpc-id "$VPC_ID" --tag-specifications 'ResourceType=security-group,Tags=[{Key=Name,Value=import-ssm-sg}]' --query GroupId --output text)
save_id SG_ID "$SG_ID"

echo '[6/10] IAM Role 생성'
aws iam create-role --role-name "$ROLE" --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}' --query Role.RoleName --output text
save_id ROLE "$ROLE"
aws iam attach-role-policy --role-name "$ROLE" --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore

echo '[7/10] 인스턴스 프로파일 생성'
aws iam create-instance-profile --instance-profile-name "$PROFILE" --query InstanceProfile.InstanceProfileName --output text
save_id PROFILE "$PROFILE"
aws iam add-role-to-instance-profile --instance-profile-name "$PROFILE" --role-name "$ROLE"

echo '[8/10] EC2 AMI 확인'
AMI_ID=$(aws ssm get-parameter --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 --query Parameter.Value --output text)
save_id AMI_ID "$AMI_ID"

echo '[9/10] EC2 1대 생성 (IAM 전파 지연 시 재시도)'
TOKEN="import-$SUFFIX"
for attempt in {1..12}; do
  if result=$(aws ec2 run-instances --image-id "$AMI_ID" --instance-type t3.micro --count 1 --subnet-id "$SUBNET_ID" --security-group-ids "$SG_ID" --associate-public-ip-address --iam-instance-profile "Name=$PROFILE" --metadata-options HttpTokens=required --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=import-ec2}]' --client-token "$TOKEN" --query 'Instances[0].InstanceId' --output text 2>&1); then
    EC2_ID="$result"
    break
  fi
  if [[ "$result" == *InvalidParameterValue* && "$result" == *[Pp]rofile* && "$attempt" -lt 12 ]]; then
    echo 'IAM 프로파일 전파 대기...'
    sleep 10
  else
    echo "$result" >&2
    exit 1
  fi
done
save_id EC2_ID "$EC2_ID"
aws ec2 wait instance-running --instance-ids "$EC2_ID"

echo '[10/10] SSM Online 확인 및 접속'
cat "$IDS"
for attempt in {1..60}; do
  status=$(aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$EC2_ID" --query 'InstanceInformationList[0].PingStatus' --output text)
  if [[ "$status" == Online ]]; then
    echo 'SSM Online. 세션을 시작합니다. 종료는 exit 입니다.'
    aws ssm start-session --target "$EC2_ID"
    exit 0
  fi
  echo "SSM 등록 대기: $status ($attempt/60)"
  sleep 10
done
echo "SSM이 Online 상태가 되지 않았습니다. 리소스는 이미 생성되었습니다. 스크립트를 다시 실행하지 말고 AWS 콘솔에서 확인하세요." >&2
echo "재접속 명령: aws ssm start-session --region ap-northeast-2 --target $EC2_ID" >&2
exit 1
