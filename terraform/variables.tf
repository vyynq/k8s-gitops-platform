variable "cluster_name" {
  description = "Name of the local kind cluster."
  type        = string
  default     = "platform"
}

variable "kubernetes_version" {
  description = "kindest/node image tag, i.e. the Kubernetes version of the cluster."
  type        = string
  default     = "v1.36.4"
}

variable "worker_count" {
  description = "Number of worker nodes. One fits a laptop with ~4 GB given to Docker; use 2+ to test node failure."
  type        = number
  default     = 1
}

variable "gitops_repo_url" {
  description = "Git repository ArgoCD watches."
  type        = string
  default     = "https://github.com/vyynq/k8s-gitops-platform.git"
}

variable "gitops_revision" {
  description = "Branch, tag or commit ArgoCD tracks."
  type        = string
  default     = "main"
}

variable "argocd_chart_version" {
  description = "Version of the argo-cd Helm chart."
  type        = string
  default     = "10.21.1"
}
