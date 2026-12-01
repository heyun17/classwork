# locals.tf
locals {
  # 현재 선택된 워크스페이스 이름 (dev / prod)
  env = terraform.workspace

  # 이름 규칙: <project>-<env>
  name_prefix = "${var.project}-${local.env}"

  # 공통 태그 + 환경별 추가 태그를 합친다
  common_tags = merge(
    {
      Project     = var.project
      Environment = local.env
      ManagedBy   = "terraform"
    },
    var.extra_tags
  )
}