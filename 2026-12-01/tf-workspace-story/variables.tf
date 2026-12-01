# variables.tf
variable "project" {
  description = "프로젝트 이름. S3 버킷 이름 접두어로 쓴다"
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9-]{3,20}$", var.project))
    error_message = "project는 소문자, 숫자, 하이픈으로 3~20자여야 합니다."
  }
}

variable "region" {
  description = "AWS 리전"
  type        = string
  default     = "ap-northeast-2"
}

variable "env" {
  description = "이 tfvars가 어느 환경용인지. 워크스페이스 이름과 같아야 한다"
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.env)
    error_message = "env는 dev 또는 prod만 가능합니다."
  }
}

variable "bucket_names" {
  description = "만들 버킷의 용도 목록 (예: app, logs)"
  type        = list(string)
}

variable "versioning" {
  description = "S3 버전 관리 사용 여부"
  type        = bool
  default     = false
}

variable "extra_tags" {
  description = "환경별로 추가할 태그"
  type        = map(string)
  default     = {}
}