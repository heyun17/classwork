# 보안그룹: 들어오는 규칙 없음(Ep7에서 ALB만 추가), 나가는 것만 허용
resource "aws_security_group" "node" {
  name        = "${var.name}-node-sg"
  description = "k3s node"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${var.name}-node-sg" }
}

resource "aws_vpc_security_group_egress_rule" "node_all" {
  security_group_id = aws_security_group.node.id
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"
}

# 최신 Ubuntu 24.04 AMI (SSM 에이전트 기본 포함)
data "aws_ssm_parameter" "ubuntu" {
  name = "/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
}

resource "aws_instance" "node" {
  ami                         = data.aws_ssm_parameter.ubuntu.value
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.private[0].id
  associate_public_ip_address = false
  vpc_security_group_ids      = [aws_security_group.node.id]
  iam_instance_profile        = aws_iam_instance_profile.node.name

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2 # Ep4에서 2로 바꾼다
  }

  root_block_device {
    volume_size = 20
    volume_type = "gp3"
  }

  lifecycle {
    ignore_changes = [ami]
  }

  tags       = { Name = "${var.name}-node" }
  depends_on = [aws_route_table_association.private, aws_nat_gateway.main]
}