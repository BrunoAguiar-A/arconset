from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from google.auth.transport import requests
from google.oauth2 import id_token
from jose import JWTError, jwt
from datetime import datetime, timedelta
from .config import settings
from .security import security_manager, limiter
import secrets
import hashlib

# Security scheme com validação rigorosa
security = HTTPBearer(auto_error=False)

class SecureGoogleAuth:
    """Autenticação Google com segurança máxima"""
    
    def __init__(self):
        self.google_client_id = settings.GOOGLE_CLIENT_ID
        # Tokens ativos (para invalidação)
        self.active_tokens: dict = {}
        # Sessions ativas
        self.active_sessions: dict = {}
    
    async def verify_google_token(self, token: str, request: Request) -> dict:
        """Verifica token do Google com validações extras"""
        
        client_ip = request.client.host
        
        # Rate limiting por IP
        if not security_manager.check_failed_attempts(client_ip):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Muitas tentativas. Tente novamente em 15 minutos."
            )
        
        try:
            # Verificar token com Google
            idinfo = id_token.verify_oauth2_token(
                token, 
                requests.Request(), 
                self.google_client_id
            )
            
            # Validações rigorosas
            if idinfo['iss'] not in ['accounts.google.com', 'https://accounts.google.com']:
                raise ValueError('Emissor inválido')
            
            if not idinfo.get('email_verified', False):
                raise ValueError('Email não verificado')
            
            # Verificar se email está autorizado
            email = idinfo['email'].lower().strip()
            if not security_manager.is_email_authorized(email):
                security_manager.record_failed_attempt(client_ip, email)
                security_manager.log_security_event(
                    "UNAUTHORIZED_EMAIL_ATTEMPT",
                    email,
                    client_ip
                )
                raise ValueError('Email não autorizado')
            
            # Log de sucesso
            security_manager.log_security_event(
                "SUCCESSFUL_GOOGLE_AUTH",
                email,
                client_ip
            )
            
            return {
                'email': email,
                'name': idinfo['name'],
                'picture': idinfo.get('picture'),
                'google_id': idinfo['sub'],
                'verified': idinfo.get('email_verified', False)
            }
            
        except ValueError as e:
            security_manager.record_failed_attempt(client_ip)
            security_manager.log_security_event(
                "FAILED_GOOGLE_AUTH",
                None,
                client_ip,
                {"error": str(e)}
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Falha na autenticação"
            )
    
    def create_secure_access_token(self, user_data: dict, request: Request) -> dict:
        """Cria token JWT ultra seguro"""
        
        # Gerar ID único para a sessão
        session_id = secrets.token_urlsafe(32)
        jti = secrets.token_urlsafe(16)  # JWT ID único
        
        # Dados do token
        now = datetime.utcnow()
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
        payload = {
            "email": user_data['email'],
            "name": user_data['name'],
            "picture": user_data.get('picture'),
            "google_id": user_data['google_id'],
            "session_id": session_id,
            "jti": jti,
            "iat": now.timestamp(),
            "exp": expire.timestamp(),
            "ip": request.client.host,
            "user_agent_hash": hashlib.sha256(
                request.headers.get("user-agent", "").encode()
            ).hexdigest()[:16]
        }
        
        # Criar token
        access_token = jwt.encode(
            payload, 
            settings.SECRET_KEY, 
            algorithm=settings.ALGORITHM
        )
        
        # Registrar token ativo
        self.active_tokens[jti] = {
            "email": user_data['email'],
            "session_id": session_id,
            "created_at": now,
            "expires_at": expire,
            "ip": request.client.host
        }
        
        # Limpar tokens expirados
        self._cleanup_expired_tokens()
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "session_id": session_id
        }
    
    def verify_access_token(self, token: str, request: Request) -> dict:
        """Verifica token JWT com validações extras"""
        
        try:
            # Decodificar token
            payload = jwt.decode(
                token, 
                settings.SECRET_KEY, 
                algorithms=[settings.ALGORITHM]
            )
            
            # Validações de segurança
            jti = payload.get("jti")
            if not jti or jti not in self.active_tokens:
                raise JWTError("Token não encontrado ou inválido")
            
            # Verificar IP (opcional, pode ser muito restritivo)
            # if payload.get("ip") != request.client.host:
            #     raise JWTError("IP não coincide")
            
            # Verificar User-Agent hash (detecção básica de roubo de token)
            current_ua_hash = hashlib.sha256(
                request.headers.get("user-agent", "").encode()
            ).hexdigest()[:16]
            
            if payload.get("user_agent_hash") != current_ua_hash:
                security_manager.log_security_event(
                    "SUSPICIOUS_TOKEN_USAGE",
                    payload.get("email"),
                    request.client.host,
                    {"reason": "User-Agent mismatch"}
                )
                # Em produção, considere invalidar o token
            
            # Verificar se email ainda está autorizado
            email = payload.get("email")
            if not security_manager.is_email_authorized(email):
                raise JWTError("Email não autorizado")
            
            return payload
            
        except JWTError as e:
            security_manager.log_security_event(
                "INVALID_TOKEN_ATTEMPT",
                None,
                request.client.host,
                {"error": str(e)}
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido"
            )
    
    def invalidate_token(self, jti: str):
        """Invalida token específico"""
        if jti in self.active_tokens:
            del self.active_tokens[jti]
    
    def invalidate_all_user_tokens(self, email: str):
        """Invalida todos os tokens de um usuário"""
        tokens_to_remove = []
        for jti, token_data in self.active_tokens.items():
            if token_data["email"] == email:
                tokens_to_remove.append(jti)
        
        for jti in tokens_to_remove:
            del self.active_tokens[jti]
    
    def _cleanup_expired_tokens(self):
        """Remove tokens expirados da memória"""
        now = datetime.utcnow()
        expired_tokens = []
        
        for jti, token_data in self.active_tokens.items():
            if token_data["expires_at"] < now:
                expired_tokens.append(jti)
        
        for jti in expired_tokens:
            del self.active_tokens[jti]

# Instância global
secure_google_auth = SecureGoogleAuth()

# Dependency para autenticação obrigatória
async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Dependency ultra segura para obter usuário atual"""
    
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação necessário"
        )
    
    # Verificar token
    payload = secure_google_auth.verify_access_token(credentials.credentials, request)
    
    # Retornar dados do usuário
    return {
        'email': payload.get("email"),
        'name': payload.get("name"),
        'picture': payload.get("picture"),
        'session_id': payload.get("session_id"),
        'jti': payload.get("jti")
    }

# Rate limiting decorators
from slowapi.errors import RateLimitExceeded

# Importar require_auth
async def require_auth(user: dict = Depends(get_current_user)):
    """Dependency que força autenticação em rotas protegidas"""
    return user

# Rate limits por endpoint
auth_rate_limit = limiter.limit("5/minute")  # Login
api_rate_limit = limiter.limit("100/minute")  # APIs normais
sensitive_rate_limit = limiter.limit("20/minute")  # Operações sensíveis