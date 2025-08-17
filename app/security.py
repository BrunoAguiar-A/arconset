import secrets
import hashlib
import bleach
from typing import List, Optional
from cryptography.fernet import Fernet
from passlib.context import CryptContext
from datetime import datetime, timedelta
import structlog
import json
from fastapi import Request, HTTPException, status
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from .config import settings

# Logger estruturado para auditoria
logger = structlog.get_logger()

# Rate Limiter - protege contra ataques
limiter = Limiter(key_func=get_remote_address)

# Contexto de criptografia para senhas
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class SecurityManager:
    """Gerenciador central de segurança"""
    
    def __init__(self):
        # Chave para criptografia de dados sensíveis
        self.encryption_key = self._get_or_generate_encryption_key()
        self.cipher_suite = Fernet(self.encryption_key)
        
        # Lista de IPs bloqueados (blacklist)
        self.blocked_ips: set = set()
        
        # Tentativas de login falhadas
        self.failed_attempts: dict = {}
        
        # Emails autorizados (whitelist rígida) - do config
        authorized_emails_str = getattr(settings, 'AUTHORIZED_EMAILS', '')
        if authorized_emails_str:
            self.authorized_emails = {email.strip().lower() for email in authorized_emails_str.split(',')}
        else:
            self.authorized_emails = {
                "brunoaguiar449@gmail.com",     # SUBSTITUA pelo seu email
                "arconset@gmail.com",           # SUBSTITUA pelo email do seu pai
            }
    
    def _get_or_generate_encryption_key(self) -> bytes:
        """Gera ou recupera chave de criptografia"""
        # Em produção, isso deve vir de um serviço seguro (AWS KMS, etc.)
        key_string = settings.SECRET_KEY + "ENCRYPTION_SALT"
        return Fernet.generate_key()  # Para produção, use AWS KMS
    
    def encrypt_sensitive_data(self, data: str) -> str:
        """Criptografa dados sensíveis"""
        try:
            encrypted = self.cipher_suite.encrypt(data.encode())
            return encrypted.decode()
        except Exception as e:
            logger.error("Erro ao criptografar dados", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro interno de segurança"
            )
    
    def decrypt_sensitive_data(self, encrypted_data: str) -> str:
        """Descriptografa dados sensíveis"""
        try:
            decrypted = self.cipher_suite.decrypt(encrypted_data.encode())
            return decrypted.decode()
        except Exception as e:
            logger.error("Erro ao descriptografar dados", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro interno de segurança"
            )
    
    def sanitize_input(self, text: str) -> str:
        """Sanitiza entrada do usuário contra XSS"""
        if not text:
            return ""
        
        # Remove tags HTML perigosas
        clean_text = bleach.clean(text, tags=[], attributes={}, strip=True)
        
        # Remove caracteres perigosos
        dangerous_chars = ['<', '>', '"', "'", '&', '\0']
        for char in dangerous_chars:
            clean_text = clean_text.replace(char, '')
        
        return clean_text.strip()
    
    def log_security_event(self, event_type: str, user_email: str = None, 
                          ip_address: str = None, details: dict = None):
        """Log de eventos de segurança para auditoria"""
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": event_type,
            "user_email": user_email,
            "ip_address": ip_address,
            "details": details or {}
        }
        
        logger.info("Security Event", **log_data)
    
    def check_failed_attempts(self, ip_address: str, email: str = None) -> bool:
        """Verifica tentativas de login falhadas"""
        key = f"{ip_address}:{email}" if email else ip_address
        
        if key in self.failed_attempts:
            attempts = self.failed_attempts[key]
            
            # Se mais de 5 tentativas em 15 minutos, bloquear
            if attempts['count'] >= 5:
                time_diff = datetime.now() - attempts['last_attempt']
                if time_diff < timedelta(minutes=15):
                    self.log_security_event(
                        "BLOCKED_TOO_MANY_ATTEMPTS",
                        email,
                        ip_address,
                        {"attempts": attempts['count']}
                    )
                    return False
                else:
                    # Reset após 15 minutos
                    del self.failed_attempts[key]
        
        return True
    
    def record_failed_attempt(self, ip_address: str, email: str = None):
        """Registra tentativa de login falhada"""
        key = f"{ip_address}:{email}" if email else ip_address
        
        if key in self.failed_attempts:
            self.failed_attempts[key]['count'] += 1
            self.failed_attempts[key]['last_attempt'] = datetime.now()
        else:
            self.failed_attempts[key] = {
                'count': 1,
                'last_attempt': datetime.now()
            }
    
    def is_email_authorized(self, email: str) -> bool:
        """Verifica se email está na whitelist"""
        return email.lower().strip() in self.authorized_emails
    
    def generate_secure_token(self, length: int = 32) -> str:
        """Gera token seguro"""
        return secrets.token_urlsafe(length)
    
    def hash_sensitive_identifier(self, identifier: str) -> str:
        """Hash de identificadores sensíveis (CPF, CNPJ, etc.)"""
        salt = settings.SECRET_KEY.encode()
        return hashlib.pbkdf2_hmac('sha256', identifier.encode(), salt, 100000).hex()

# Instância global do gerenciador de segurança
security_manager = SecurityManager()

# Middleware de segurança
async def security_middleware(request: Request, call_next):
    """Middleware de segurança aplicado a todas as requests"""
    
    # Obter IP do cliente
    client_ip = get_remote_address(request)
    
    # Verificar se IP está bloqueado
    if client_ip in security_manager.blocked_ips:
        security_manager.log_security_event(
            "BLOCKED_IP_ACCESS",
            ip_address=client_ip
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso bloqueado"
        )
    
    # Log da request (apenas em desenvolvimento)
    if settings.DEBUG:
        security_manager.log_security_event(
            "API_REQUEST",
            ip_address=client_ip,
            details={
                "method": request.method,
                "url": str(request.url),
                "user_agent": request.headers.get("user-agent")
            }
        )
    
    # Processar request
    response = await call_next(request)
    
    # Adicionar headers de segurança
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    
    return response

# Função para validar dados sensíveis
def validate_financial_data(amount: float, description: str) -> tuple[float, str]:
    """Valida e sanitiza dados financeiros"""
    
    # Validar valor
    if amount <= 0 or amount > 1000000:  # Limite máximo de R$ 1 milhão
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valor inválido"
        )
    
    # Sanitizar descrição
    clean_description = security_manager.sanitize_input(description)
    
    if len(clean_description) > 500:  # Limite de caracteres
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Descrição muito longa"
        )
    
    return round(amount, 2), clean_description