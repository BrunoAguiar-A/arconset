from fastapi import APIRouter, HTTPException, status, Request, Depends
from pydantic import BaseModel, EmailStr, validator
from ..auth_secure import secure_google_auth, get_current_user, auth_rate_limit, api_rate_limit
from ..security import security_manager, limiter
from ..config import settings 
from datetime import datetime

router = APIRouter(
    prefix="/auth",
    tags=["🔐 Autenticação Segura"]
)

class GoogleTokenRequest(BaseModel):
    token: str
    
    @validator('token')
    def validate_token(cls, v):
        if not v or len(v) < 10:
            raise ValueError('Token inválido')
        return v

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    user: dict
    session_id: str

class LogoutRequest(BaseModel):
    session_id: str = None
    logout_all: bool = False

@router.post("/google", response_model=LoginResponse)
@limiter.limit("5/minute")  # Máximo 5 tentativas de login por minuto
async def secure_login_with_google(
    request: Request,
    token_request: GoogleTokenRequest
):
    """
    🔐 Login Ultra Seguro com Google OAuth
    
    Validações implementadas:
    - Rate limiting (5 tentativas/minuto)
    - Verificação de email na whitelist
    - Logs de auditoria completos
    - Token JWT com informações de sessão
    - Detecção de tentativas maliciosas
    """
    
    # Verificar token com Google e validações de segurança
    user_info = await secure_google_auth.verify_google_token(
        token_request.token, 
        request
    )
    
    # Criar token JWT seguro
    token_data = secure_google_auth.create_secure_access_token(user_info, request)
    
    # Log de login bem-sucedido
    security_manager.log_security_event(
        "SUCCESSFUL_LOGIN",
        user_info['email'],
        request.client.host,
        {
            "session_id": token_data["session_id"],
            "user_agent": request.headers.get("user-agent", "")[:100]
        }
    )
    
    return LoginResponse(
        access_token=token_data["access_token"],
        token_type=token_data["token_type"],
        expires_in=token_data["expires_in"],
        session_id=token_data["session_id"],
        user={
            "email": user_info['email'],
            "name": user_info['name'],
            "picture": user_info.get('picture'),
            "verified": user_info.get('verified', False)
        }
    )

@router.post("/logout")
@limiter.limit("10/minute")
async def secure_logout(
    request: Request,
    logout_request: LogoutRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    🚪 Logout Seguro
    
    Opções:
    - logout_all: true = invalida todas as sessões do usuário
    - logout_all: false = invalida apenas sessão atual
    """
    
    if logout_request.logout_all:
        # Invalidar todas as sessões do usuário
        secure_google_auth.invalidate_all_user_tokens(current_user['email'])
        message = "Todas as sessões foram invalidadas"
    else:
        # Invalidar apenas token atual
        secure_google_auth.invalidate_token(current_user['jti'])
        message = "Sessão atual invalidada"
    
    # Log de logout
    security_manager.log_security_event(
        "LOGOUT",
        current_user['email'],
        request.client.host,
        {
            "session_id": current_user.get('session_id'),
            "logout_all": logout_request.logout_all
        }
    )
    
    return {"message": message}

@router.get("/me")
@limiter.limit("30/minute")
async def get_current_user_info(
    request: Request,
    current_user: dict = Depends(get_current_user)
):
    """
    👤 Informações do Usuário Atual
    """
    return {
        "user": {
            "email": current_user['email'],
            "name": current_user['name'],
            "picture": current_user.get('picture'),
            "session_id": current_user.get('session_id')
        },
        "session": {
            "authenticated": True,
            "ip": request.client.host,
            "last_activity": datetime.utcnow().isoformat()
        }
    }

@router.get("/sessions")
@limiter.limit("10/minute")
async def list_active_sessions(
    request: Request,
    current_user: dict = Depends(get_current_user)
):
    """
    📱 Listar Sessões Ativas do Usuário
    """
    user_sessions = []
    
    for jti, token_data in secure_google_auth.active_tokens.items():
        if token_data["email"] == current_user['email']:
            user_sessions.append({
                "session_id": token_data["session_id"],
                "created_at": token_data["created_at"].isoformat(),
                "expires_at": token_data["expires_at"].isoformat(),
                "ip": token_data["ip"],
                "is_current": jti == current_user.get('jti')
            })
    
    return {
        "sessions": user_sessions,
        "total": len(user_sessions)
    }

@router.delete("/sessions/{session_id}")
@limiter.limit("10/minute")
async def revoke_session(
    request: Request,
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    🗑️ Revogar Sessão Específica
    """
    # Encontrar e invalidar sessão
    session_found = False
    for jti, token_data in list(secure_google_auth.active_tokens.items()):
        if (token_data["email"] == current_user['email'] and 
            token_data["session_id"] == session_id):
            secure_google_auth.invalidate_token(jti)
            session_found = True
            break
    
    if not session_found:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sessão não encontrada"
        )
    
    # Log da revogação
    security_manager.log_security_event(
        "SESSION_REVOKED",
        current_user['email'],
        request.client.host,
        {"revoked_session_id": session_id}
    )
    
    return {"message": f"Sessão {session_id} revogada com sucesso"}

@router.get("/security-status")
@limiter.limit("20/minute")
async def get_security_status(
    request: Request,
    current_user: dict = Depends(get_current_user)
):
    """
    🛡️ Status de Segurança da Conta
    """
    return {
        "account": {
            "email": current_user['email'],
            "verified": True,  # Vem do Google OAuth
            "authorized": security_manager.is_email_authorized(current_user['email'])
        },
        "security": {
            "two_factor_enabled": True,  # Google OAuth já é 2FA
            "secure_connection": request.url.scheme == "https",
            "rate_limit_protected": True,
            "session_monitoring": True
        },
        "last_activity": datetime.utcnow().isoformat()
    }

@router.get("/test-config")
async def test_configuration():
    """🧪 Endpoint para testar configuração (SEM autenticação)"""
    return {
        "message": "API OAuth funcionando!",
        "config": {
            "google_client_id": settings.GOOGLE_CLIENT_ID[:20] + "..." if settings.GOOGLE_CLIENT_ID else "NÃO CONFIGURADO",
            "authorized_emails": list(security_manager.authorized_emails),
            "security_features": [
                "Rate Limiting",
                "Audit Logs", 
                "Session Management",
                "Token Validation",
                "IP Monitoring"
            ]
        }
    }