output "instance_id" {
  value = aws_instance.node.id
}

output "ssm_session" {
  description = "EC2 접속 명령"
  value       = "aws ssm start-session --target ${aws_instance.node.id}"
}