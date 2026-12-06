[2일차 준비 파일]

unzip day2-prep.zip
cd day2-prep
./setup.sh
source ~/.bashrc

그다음 노션 "[2일차] 시작" 페이지 1번부터 진행 (cd ~/shop-eks → tp → ta)

들어 있는 것
- shop-eks/   1일차 6️⃣까지의 Terraform (VPC + EKS + EBS CSI + ALB 권한 + ECR)
- shop-web/   내 이미지 (Dockerfile, index.html)
- tf-helpers.sh  t / tp / ta / tc 함수
- setup.sh    복사, 함수 등록, 내 IP 반영, init, 워크스페이스 dev/prod, 이미지 빌드
