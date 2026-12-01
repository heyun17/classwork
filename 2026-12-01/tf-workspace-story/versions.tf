terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.region

  /* 이 provider로 만드는 모든 리소스에 
공통 태그가 자동으로 붙는다
*/
  default_tags {
    tags = local.common_tags
  }
}