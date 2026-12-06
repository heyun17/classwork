#!/usr/bin/env bash
# 2일차 준비: ~/shop-eks, ~/shop-web 배치 + 도구 확인 + init + 워크스페이스 + 이미지 빌드
set -e
HERE=$(cd "$(dirname "$0")" && pwd)

echo "== 1. 폴더 복사 =="
if [ -d ~/shop-eks ]; then
  echo "~/shop-eks 가 이미 있다 → 건너뜀 (state 보호)"
else
  cp -r "$HERE/shop-eks" ~/shop-eks
fi
[ -d ~/shop-web ] || cp -r "$HERE/shop-web" ~/shop-web

echo "== 2. t / tp / ta / tc 함수 등록 =="
cp "$HERE/tf-helpers.sh" ~/.tf-helpers.sh
grep -q 'tf-helpers.sh' ~/.bashrc || echo '[ -f ~/.tf-helpers.sh ] && . ~/.tf-helpers.sh' >> ~/.bashrc

echo "== 3. 도구 확인 =="
for c in aws terraform kubectl helm docker; do
  if command -v $c >/dev/null; then echo "OK  $c"; else echo "없음 $c  ← 설치 필요"; fi
done

echo "== 4. admin_cidrs를 내 공인 IP로 =="
MYIP=$(curl -s https://checkip.amazonaws.com)
sed -i "s|203.0.113.10/32|${MYIP}/32|" ~/shop-eks/dev.tfvars ~/shop-eks/prod.tfvars
grep admin_cidrs ~/shop-eks/dev.tfvars

echo "== 5. init + 워크스페이스 =="
cd ~/shop-eks
terraform init
terraform workspace select dev 2>/dev/null || terraform workspace new dev
terraform workspace list | grep -q prod || terraform workspace new prod
terraform workspace select dev

echo "== 6. 이미지 빌드 (shop-web:v1) =="
if command -v docker >/dev/null; then
  cd ~/shop-web && docker build -t shop-web:v1 .
else
  echo "docker 없음 → 설치 후: cd ~/shop-web && docker build -t shop-web:v1 ."
fi

echo
echo "완료. 다음:  source ~/.bashrc  →  cd ~/shop-eks  →  aws sts get-caller-identity  →  tp  →  ta"
