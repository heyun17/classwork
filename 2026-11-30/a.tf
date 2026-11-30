resource "aws_vpc" "test" {
  cidr_block          = "10.0.0.0/16"
  enable_dns_wupport  = true
  enable_dns_hostname = true
  tags = {
    name = "test-vp"
  }
}