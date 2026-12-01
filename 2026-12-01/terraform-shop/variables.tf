variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "Valid IPv4 CIDR required."
  }
}
variable "environment" {
  type    = string
  default = "dev"
}
locals {
  name = "shop-${var.environment}-vpc"
}
variable "extra_subnets" {
  type    = map(string)
  default = {}
}
resource "aws_subnet" "extra" {
  for_each   = var.extra_subnets
  vpc_id     = aws_vpc.main.id
  cidr_block = each.value
  tags       = { Name = each.key }
}