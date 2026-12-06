locals {
  name = "shop-${terraform.workspace}" # shop-dev / shop-prod
  azs  = ["${var.region}a", "${var.region}c"]

  # 10.0.0.0/16 → private 10.0.0.0/20, 10.0.16.0/20 / public 10.0.48.0/24, 10.0.49.0/24
  private_subnets = [for i, az in local.azs : cidrsubnet(var.vpc_cidr, 4, i)]
  public_subnets  = [for i, az in local.azs : cidrsubnet(var.vpc_cidr, 8, 48 + i)]
}
