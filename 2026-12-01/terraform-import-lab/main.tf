terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-northeast-2"
}

resource "aws_vpc" "imported" {
  cidr_block           = "10.90.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "import-vpc"
  }
}

resource "aws_instance" "imported" {
  ami           = "ami-03f8d2bb26cac5e1e"
  instance_type = "t3.micro"
}