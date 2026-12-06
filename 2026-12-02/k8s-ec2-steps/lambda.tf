data "archive_file" "recommend" {
  type        = "zip"
  source_file = "${path.module}/lambda/recommend.py"
  output_path = "${path.module}/.build/recommend.zip"
}

resource "aws_iam_role" "lambda" {
  name = "${var.name}-lambda-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_logs" {
  role       = aws_iam_role.lambda.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_lambda_function" "recommend" {
  function_name    = "${var.name}-recommend"
  role             = aws_iam_role.lambda.arn
  runtime          = "python3.12"
  handler          = "recommend.handler"
  filename         = data.archive_file.recommend.output_path
  source_code_hash = data.archive_file.recommend.output_base64sha256
  timeout          = 5
}

resource "aws_cloudwatch_log_group" "recommend" {
  name              = "/aws/lambda/${aws_lambda_function.recommend.function_name}"
  retention_in_days = 1
}

resource "aws_lb_target_group" "lambda" {
  name        = "${var.name}-lambda-tg"
  target_type = "lambda"
}

# Lambda의 리소스 기반 정책: "이 대상 그룹(ALB)이 나를 불러도 된다"
resource "aws_lambda_permission" "alb" {
  statement_id  = "AllowALBInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.recommend.function_name
  principal     = "elasticloadbalancing.amazonaws.com"
  source_arn    = aws_lb_target_group.lambda.arn
}

resource "aws_lb_target_group_attachment" "lambda" {
  target_group_arn = aws_lb_target_group.lambda.arn
  target_id        = aws_lambda_function.recommend.arn
  depends_on       = [aws_lambda_permission.alb] # 허가가 먼저 있어야 등록된다
}

resource "aws_lb_listener_rule" "lambda" {
  listener_arn = aws_lb_listener.http.arn
  priority     = 10

  condition {
    path_pattern {
      values = ["/lambda", "/lambda/*"]
    }
  }

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.lambda.arn
  }
}