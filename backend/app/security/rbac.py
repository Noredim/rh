PERMISSIONS: dict[str, str] = {
    "models:read": "Visualizar modelos de escala e versões",
    "models:write": "Criar, editar e versionar modelos de escala",
    "models:homologate": "Homologar e arquivar versões de modelos",
    "simulations:run": "Executar simulações e validações no tenant",
    "simulations:read": "Visualizar e comparar cálculos salvos na empresa",
    "rules:read": "Consultar perfis normativos e regras versionadas",
    "tenant:manage_users": "Convidar, gerenciar usuários e papéis da empresa",
    "tenant:manage_settings": "Gerenciar configurações e onboarding da empresa",
    "units:manage": "Gerenciar empresas, unidades e setores",
    "audit:read": "Consultar logs de auditoria da empresa",
}

DEFAULT_ROLES: dict[str, dict[str, object]] = {
    "ADMIN_EMPRESA": {
        "name": "Administrador da Empresa",
        "description": "Administração completa da empresa contratante",
        "permissions": list(PERMISSIONS.keys()),
    },
    "RH_DP": {
        "name": "RH / Departamento Pessoal",
        "description": "Modelagem, simulação, validação e homologação trabalhista",
        "permissions": [
            "models:read",
            "models:write",
            "models:homologate",
            "simulations:run",
            "simulations:read",
            "rules:read",
            "units:manage",
            "audit:read",
        ],
    },
    "GESTOR": {
        "name": "Gestor Operacional",
        "description": "Planejamento e simulação de escalas nas unidades autorizadas",
        "permissions": [
            "models:read",
            "models:write",
            "simulations:run",
            "simulations:read",
            "rules:read",
        ],
    },
    "AUDITOR": {
        "name": "Auditor",
        "description": "Leitura de modelos, validações e trilha de auditoria",
        "permissions": [
            "models:read",
            "simulations:read",
            "rules:read",
            "audit:read",
        ],
    },
    "APENAS_CALCULADORA": {
        "name": "Apenas Calculadora",
        "description": "Acesso exclusivo à Calculadora de Escalas e ao Comparativo de Escalas",
        "permissions": [
            "simulations:run",
            "simulations:read",
        ],
    },
    "COLABORADOR": {
        "name": "Colaborador",
        "description": "Consulta básica autorizada",
        "permissions": ["rules:read"],
    },
}
