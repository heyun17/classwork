# Terraform 워크스페이스 도우미 (S3 실습 Ep6)
alias t="terraform"
alias tws="terraform workspace show"

tp() {
  local ws; ws=$(terraform workspace show)
  echo "▶ workspace: ${ws}  /  var-file: ${ws}.tfvars"
  terraform plan -var-file="${ws}.tfvars" "$@"
}

ta() {
  local ws; ws=$(terraform workspace show)
  echo "▶ workspace: ${ws}  /  var-file: ${ws}.tfvars"
  if [ "$ws" = "prod" ]; then
    read -r -p "⚠️  prod에 적용합니다. 계속하려면 prod 입력: " ans
    [ "$ans" = "prod" ] || { echo "취소했습니다."; return 1; }
  fi
  terraform apply -var-file="${ws}.tfvars" "$@"
}

tc() {
  terraform console -var-file="$(terraform workspace show).tfvars"
}
