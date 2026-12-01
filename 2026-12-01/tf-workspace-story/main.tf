# main.tf

# 버킷 목록만큼 반복 생성
resource "aws_s3_bucket" "this" {
  for_each = toset(var.bucket_names)

  bucket        = "${local.name_prefix}-${each.key}"
  force_destroy = true # 실습용: 객체가 남아 있어도 destroy 가능

  lifecycle {
    # 안전장치: 워크스페이스와 tfvars가 다르면 plan 단계에서 멈춘다
    precondition {
      condition     = var.env == terraform.workspace
      error_message = "워크스페이스(${terraform.workspace})와 tfvars의 env(${var.env})가 다릅니다. -var-file을 확인하세요."
    }
  }
}

# versioning = true 일 때만 만든다 (false면 빈 집합 → 0개)
resource "aws_s3_bucket_versioning" "this" {
  for_each = var.versioning ? toset(var.bucket_names) : toset([])

  bucket = aws_s3_bucket.this[each.key].id

  versioning_configuration {
    status = "Enabled"
  }
}