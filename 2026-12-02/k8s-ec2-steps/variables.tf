variable "region" {
  default = "ap-northeast-2"
}

variable "name" {
  default = "k8s-lab"
}

variable "vpc_cidr" {
  default = "10.20.0.0/16"
}

variable "instance_type" {
  default = "t3.medium" # k3s는 메모리 2GB 이상 권장
}