output "kubeconfig_path" {
  description = "Kubeconfig of the cluster. export KUBECONFIG=<this> to use kubectl."
  value       = kind_cluster.this.kubeconfig_path
}

output "argocd_ui" {
  description = "How to reach the ArgoCD UI."
  value       = "kubectl -n argocd port-forward svc/argocd-server 8080:80  ->  http://localhost:8080"
}
