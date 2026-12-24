data "aws_iam_policy_document" "app_assume" {
  count = var.app_s3_bucket != "" ? 1 : 0

  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [module.eks.oidc_provider_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "${replace(module.eks.oidc_issuer_url, "https://", "")}:sub"
      values   = ["system:serviceaccount:notes:notes-api"]
    }

    condition {
      test     = "StringEquals"
      variable = "${replace(module.eks.oidc_issuer_url, "https://", "")}:aud"
      values   = ["sts.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "app_s3" {
  count = var.app_s3_bucket != "" ? 1 : 0

  statement {
    actions   = ["s3:ListBucket"]
    resources = ["arn:aws:s3:::${var.app_s3_bucket}"]
  }

  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["arn:aws:s3:::${var.app_s3_bucket}/*"]
  }
}

resource "aws_iam_role" "app" {
  count = var.app_s3_bucket != "" ? 1 : 0

  name               = "${var.cluster_name}-app-irsa"
  assume_role_policy = data.aws_iam_policy_document.app_assume[0].json
}

resource "aws_iam_policy" "app_s3" {
  count = var.app_s3_bucket != "" ? 1 : 0

  name   = "${var.cluster_name}-app-s3"
  policy = data.aws_iam_policy_document.app_s3[0].json
}

resource "aws_iam_role_policy_attachment" "app_s3" {
  count = var.app_s3_bucket != "" ? 1 : 0

  role       = aws_iam_role.app[0].name
  policy_arn = aws_iam_policy.app_s3[0].arn
}