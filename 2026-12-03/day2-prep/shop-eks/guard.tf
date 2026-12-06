# 모듈 블록에는 lifecycle을 쓸 수 없으므로 검사 전용 리소스로 안전장치를 둔다
resource "terraform_data" "env_guard" {
  lifecycle {
    precondition {
      condition     = var.env == terraform.workspace
      error_message = "워크스페이스(${terraform.workspace})와 tfvars의 env(${var.env})가 다릅니다. -var-file을 확인하세요."
    }
  }
}
