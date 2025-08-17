#!/usr/bin/env python3
"""
Script para testar autenticação Google OAuth
Execute: python test_auth.py
"""

import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def test_config():
    """Testa se configuração OAuth está funcionando"""
    print("🔧 Testando configuração OAuth...")
    
    try:
        response = requests.get(f"{BASE_URL}/auth/test-config")
        if response.status_code == 200:
            data = response.json()
            print("✅ Configuração OAuth:")
            print(f"  Client ID: {data['config']['google_client_id']}")
            print(f"  Emails autorizados: {data['config']['authorized_emails']}")
            print(f"  Recursos de segurança: {len(data['config']['security_features'])}")
            return True
        else:
            print(f"❌ Erro na configuração: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Erro ao conectar: {e}")
        return False

def test_protected_endpoint_without_auth():
    """Testa endpoint protegido sem autenticação"""
    print("\n🚫 Testando acesso sem autenticação...")
    
    try:
        response = requests.get(f"{BASE_URL}/auth/me")
        if response.status_code == 401:
            print("✅ Endpoint protegido corretamente (401)")
            return True
        else:
            print(f"❌ Endpoint deveria estar protegido! ({response.status_code})")
            return False
    except Exception as e:
        print(f"❌ Erro: {e}")
        return False

def test_endpoints_still_working():
    """Testa se endpoints básicos ainda funcionam"""
    print("\n📊 Testando endpoints...")
    
    endpoints = [
        ("/categories/", "público"),
        ("/expenses/", "protegido"),
        ("/expenses/stats", "protegido")
    ]
    
    working = 0
    for endpoint, tipo in endpoints:
        try:
            response = requests.get(f"{BASE_URL}{endpoint}")
            if tipo == "público" and response.status_code == 200:
                print(f"✅ {endpoint}: Funcionando (público)")
                working += 1
            elif tipo == "protegido" and response.status_code == 401:
                print(f"✅ {endpoint}: Protegido corretamente (401)")
                working += 1
            else:
                print(f"⚠️  {endpoint}: Status {response.status_code} - esperado: {'200' if tipo == 'público' else '401'}")
        except Exception as e:
            print(f"❌ {endpoint}: Erro {e}")
    
    return working == len(endpoints)

def show_login_instructions():
    """Mostra instruções para testar login"""
    print("\n🔐 COMO TESTAR LOGIN MANUAL:")
    print("=" * 50)
    print("1. Acesse: http://localhost:8000/docs")
    print("2. Vá para seção '🔐 Autenticação'")
    print("3. Clique em 'POST /api/v1/auth/google'")
    print("4. Clique 'Try it out'")
    print("5. No campo 'token', você precisa de um token Google válido")
    print()
    print("📝 Para obter token Google:")
    print("- Use Google OAuth Playground: https://developers.google.com/oauthplayground/")
    print("- Ou implemente frontend com Google Sign-In")
    print()
    print("🎯 PRÓXIMO PASSO: Criar frontend simples para teste!")

def main():
    print("🔐 TESTE DE AUTENTICAÇÃO - GOOGLE OAUTH")
    print("=" * 50)
    
    # Verificar se API está rodando
    try:
        response = requests.get(BASE_URL.replace("/api/v1", "/health"))
        if response.status_code == 200:
            print("✅ API está rodando!")
        else:
            print("❌ API não está respondendo")
            return
    except:
        print("❌ Não foi possível conectar à API")
        print("💡 Execute: python -m uvicorn app.main:app --reload")
        return
    
    # Executar testes
    config_ok = test_config()
    auth_ok = test_protected_endpoint_without_auth()
    endpoints_ok = test_endpoints_still_working()
    
    print("\n" + "=" * 50)
    print("📋 RESUMO DOS TESTES:")
    print(f"✅ Configuração OAuth: {'OK' if config_ok else 'FALHOU'}")
    print(f"✅ Proteção de endpoints: {'OK' if auth_ok else 'FALHOU'}")
    print(f"✅ Endpoints básicos: {'OK' if endpoints_ok else 'FALHOU'}")
    
    if config_ok and auth_ok and endpoints_ok:
        print("\n🎉 TUDO FUNCIONANDO!")
        show_login_instructions()
    else:
        print("\n❌ Alguns testes falharam. Verifique a configuração.")

if __name__ == "__main__":
    main()