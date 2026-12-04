output "instance_id" {
  value = aws_instance.host.id
}

output "public_ip" {
  value = aws_instance.host.public_ip
}

output "registry_repositories" {
  value = { for name, repository in aws_ecr_repository.app : name => repository.repository_url }
}

output "log_group" {
  value = aws_cloudwatch_log_group.app.name
}

output "backup_bucket" {
  value = one(aws_s3_bucket.backups[*].bucket)
}
