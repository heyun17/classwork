module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 21.0"

  name               = local.name # shop-dev
  kubernetes_version = var.kubernetes_version

  # API endpoint는 공개하되, 내 IP에서만 접근
  endpoint_public_access       = true
  endpoint_public_access_cidrs = var.admin_cidrs

  # apply를 실행한 IAM 주체(나)에게 클러스터 관리자 권한 (Access Entry)
  enable_cluster_creator_admin_permissions = true

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets # 노드는 프라이빗 서브넷

  addons = {
    vpc-cni                = { before_compute = true } # 노드보다 먼저 설치
    eks-pod-identity-agent = { before_compute = true }
    kube-proxy             = {}
    coredns                = {}

    aws-ebs-csi-driver = {
      pod_identity_association = [{
        role_arn        = module.ebs_csi_pod_identity.iam_role_arn
        service_account = "ebs-csi-controller-sa"
      }]
    }
  }

  eks_managed_node_groups = {
    workers = {
      ami_type       = "AL2023_x86_64_STANDARD"
      instance_types = var.node_instance_types
      min_size       = var.node_min_size
      max_size       = var.node_max_size
      desired_size   = var.node_desired_size
    }
  }
}
