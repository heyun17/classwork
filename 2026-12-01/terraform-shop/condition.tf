variable "env" {
  default = "dev"
}

locals {
  ec2_type = var.env == "prod" ? "t3.large" : "t3.micro"
}
