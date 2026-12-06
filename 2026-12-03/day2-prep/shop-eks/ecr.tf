resource "aws_ecr_repository" "shop_web" {
  name                 = "${local.name}/shop-web" # shop-dev/shop-web
  image_tag_mutability = "IMMUTABLE"              # 같은 태그 덮어쓰기 금지
  force_delete         = true                     # 실습용: 이미지가 있어도 destroy 가능
}

output "ecr_repo_url" {
  value = aws_ecr_repository.shop_web.repository_url
}
