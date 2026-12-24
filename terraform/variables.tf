variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "project" {
  type    = string
  default = "notes"
}

variable "cluster_name" {
  type    = string
  default = "notes-cluster"
}

variable "cluster_version" {
  type    = string
  default = "1.35"
}

variable "node_instance_types" {
  type    = list(string)
  default = ["t3.small"]
}

# Leave empty now. Set it to a bucket name later to create the app IRSA role.
variable "app_s3_bucket" {
  type    = string
  default = ""
}
