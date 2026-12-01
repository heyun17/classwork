variable "admin_cidr" {
  type = string
}

resource "aws_security_group" "web" {
  name        = "shop-web"
  description = "Lab HTTP from approved client"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "Lab HTTP"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = [var.admin_cidr]
  }

  egress {
    description = "HTTPS for SSM and packages"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
