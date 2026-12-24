output "gpu_private_ip" { value = aws_instance.gpu.private_ip }
output "gpu_public_ip" { value = aws_instance.gpu.public_ip }
output "gateway_public_ip" { value = aws_eip.gateway.public_ip }
output "gpu_instance_id" { value = aws_instance.gpu.id }
output "kms_key_id" { value = aws_kms_key.firm.key_id }
output "log_bucket" { value = aws_s3_bucket.logs.id }
output "dns_zone_name_servers" { value = aws_route53_zone.ai.name_servers }
