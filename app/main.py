from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .database import create_tables
from .routers import categories, expenses, reports
from .routers.auth_secure import router as auth_router  # USAR O SEGURO!

# Criar aplicação FastAPI
app = FastAPI(
    title=f"🔐 {settings.PROJECT_NAME}",
    version=settings.VERSION,
    description=f"{settings.DESCRIPTION} - Sistema Ultra Seguro",
    debug=settings.DEBUG
)

# Middleware para headers de segurança
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    
    # Headers de segurança básicos
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    
    # Cache control para endpoints sensíveis
    if "/api/" in str(request.url):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    
    # Remover header que revela tecnologia
    if "server" in response.headers:
        del response.headers["server"]
    
    return response

# CORS configurado de forma mais segura
if settings.DEBUG:
    # Desenvolvimento - mais permissivo mas controlado
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8080",
            "http://127.0.0.1:8080"
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
        allow_headers=["*"],
    )
else:
    # Produção - muito restritivo
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "https://seudominio.com",  # SUBSTITUA pelo seu domínio
            "https://www.seudominio.com"
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

# Incluir routers - AUTH SEGURO PRIMEIRO!
app.include_router(auth_router, prefix="/api/v1")
app.include_router(categories.router, prefix="/api/v1")
app.include_router(expenses.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")

@app.on_event("startup")
async def startup_event():
    """Eventos executados no startup da aplicação"""
    # Criar tabelas no banco de dados
    create_tables()
    print("🔐 API ULTRA SEGURA iniciada!")
    print(f"📊 Dashboard Financeiro v{settings.VERSION}")
    print(f"🔗 Documentação: http://localhost:{settings.API_PORT}/docs")
    print("✅ Headers de segurança ativados")
    print("✅ CORS configurado")
    print("✅ Google OAuth ULTRA SEGURO")
    print("✅ Rate limiting ativo")
    print("✅ Logs de auditoria ativados")

@app.get("/")
async def root():
    """Endpoint raiz da API"""
    return {
        "message": "Dashboard Financeiro API - ULTRA SEGURO",
        "version": settings.VERSION,
        "security": "Headers + CORS + Google OAuth + Rate Limiting + Audit Logs",
        "auth_endpoints": {
            "login": "/api/v1/auth/google",
            "me": "/api/v1/auth/me",
            "sessions": "/api/v1/auth/sessions",
            "logout": "/api/v1/auth/logout"
        },
        "docs": "/docs",
        "status": "🔒 MAXIMUM SECURITY"
    }

@app.get("/health")
async def health_check():
    """Health check da aplicação"""
    return {
        "status": "healthy",
        "version": settings.VERSION,
        "security_level": "ULTRA_SECURE"
    }

# Tratamento global de erros melhorado
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Log do erro (em produção, usar logger adequado)
    if settings.DEBUG:
        print(f"Erro em {request.url}: {str(exc)}")
    
    # Não vazar informações em produção
    detail = str(exc) if settings.DEBUG else "Erro interno do servidor"
    
    return HTTPException(
        status_code=500,
        detail=detail
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG
    )