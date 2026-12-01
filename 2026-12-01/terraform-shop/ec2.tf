resource "aws_instance" "server" {
  for_each = toset(["web", "api", "ai"])

  ami = "ami-03f8d2bb26cac5e1e"
  instance_type = local.ec2_type
  subnet_id     = aws_subnet.public.id

  tags = {
    Name = each.key
  }
}
