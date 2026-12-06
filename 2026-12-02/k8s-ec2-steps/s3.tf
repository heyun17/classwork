# 쇼핑몰 화면(index.html)을 보관하는 비공개 버킷. 그릇만 만들고, 파일은 CLI로 올린다.
resource "aws_s3_bucket" "site" {
  bucket_prefix = "${var.name}-site-"
  force_destroy = true # 실습용: 파일이 있어도 destroy 가능
}

resource "aws_s3_bucket_public_access_block" "site" {
  bucket                  = aws_s3_bucket.site.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# 프라이빗 서브넷 → S3 트래픽은 NAT를 거치지 않고 VPC 안에서 바로
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.main.id
  service_name      = "com.amazonaws.${var.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [aws_route_table.private.id]
  tags              = { Name = "${var.name}-s3-endpoint" }
}

# EC2 역할에 "이 버킷의 site/ 아래 읽기" 권한 추가
resource "aws_iam_role_policy" "s3_site_read" {
  name = "s3-site-read"
  role = aws_iam_role.node.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "s3:GetObject"
      Resource = "${aws_s3_bucket.site.arn}/site/*"
    }]
  })
}

output "bucket" {
  value = aws_s3_bucket.site.id
}