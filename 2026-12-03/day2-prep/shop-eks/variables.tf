variable "region" {
  type    = string
  default = "ap-northeast-2"
}

variable "env" {
  description = "tfvars가 어떤 환경용인지. 워크스페이스 이름과 같아야 한다"
  type        = string
  validation {
    condition     = contains(["dev", "prod"], var.env)
    error_message = "env는 dev 또는 prod만 가능합니다."
  }
}

variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}

variable "kubernetes_version" {
  type    = string
  default = "1.36"
}

variable "node_instance_types" {
  type = list(string)
}

variable "node_min_size" {
  type = number
}

variable "node_max_size" {
  type = number
}

variable "node_desired_size" {
  type = number
}

variable "admin_cidrs" {
  description = "EKS API(public endpoint)에 접근을 허용할 CIDR. 내 공인 IP/32"
  type        = list(string)
}
