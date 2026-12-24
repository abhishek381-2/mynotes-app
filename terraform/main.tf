module "network" {
  source = "./modules/network"

  project              = var.project
  cluster_name         = var.cluster_name
  vpc_cidr             = "10.0.0.0/16"
  azs                  = ["ap-south-1a", "ap-south-1b"]
  public_subnet_cidrs  = ["10.0.0.0/20", "10.0.16.0/20"]
  private_subnet_cidrs = ["10.0.32.0/20", "10.0.48.0/20"]
}

module "eks" {
  source = "./modules/eks"

  cluster_name        = var.cluster_name
  cluster_version     = var.cluster_version
  public_subnet_ids   = module.network.public_subnet_ids
  private_subnet_ids  = module.network.private_subnet_ids
  node_instance_types = var.node_instance_types
}

module "ecr" {
  source = "./modules/ecr"

  project          = var.project
  repository_names = ["notes-api", "notes-web"]
}