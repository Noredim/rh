from fastapi import APIRouter
from sqlalchemy import select

from app.core.database import system_session
from app.persistence.models.legal import (
    LegalProfile,
    LegalSource,
    PublicTemplate,
    RuleDefinition,
    RuleSetVersion,
)

router = APIRouter(tags=["legal-catalog"])


@router.get("/legal-profiles")
def list_legal_profiles() -> list[dict[str, object]]:
    with system_session(bypass_rls=True) as session:
        profiles = session.execute(select(LegalProfile).order_by(LegalProfile.code)).scalars().all()
        return [
            {
                "id": str(p.id),
                "code": p.code,
                "name": p.name,
                "regime_type": p.regime_type,
                "description": p.description,
                "is_homologated": p.is_homologated,
                "default_params": p.default_params,
            }
            for p in profiles
        ]


@router.get("/rulesets")
def list_rulesets() -> dict[str, object]:
    with system_session(bypass_rls=True) as session:
        sources = session.execute(select(LegalSource)).scalars().all()
        versions = session.execute(select(RuleSetVersion).order_by(RuleSetVersion.effective_from.desc())).scalars().all()
        rules = session.execute(select(RuleDefinition).order_by(RuleDefinition.rule_code)).scalars().all()
        return {
            "sources": [
                {
                    "code": s.code,
                    "title": s.title,
                    "citation": s.citation,
                    "published_at": s.published_at.isoformat() if s.published_at else None,
                }
                for s in sources
            ],
            "versions": [
                {
                    "id": str(v.id),
                    "code": v.code,
                    "version": v.version,
                    "effective_from": v.effective_from.isoformat(),
                    "effective_to": v.effective_to.isoformat() if v.effective_to else None,
                    "approval_status": v.approval_status,
                    "notes": v.notes,
                }
                for v in versions
            ],
            "rules": [
                {
                    "id": str(r.id),
                    "rule_set_version_id": str(r.rule_set_version_id),
                    "rule_code": r.rule_code,
                    "name": r.name,
                    "legal_basis": r.legal_basis,
                    "applicable_profiles": r.applicable_profiles,
                    "parameters": r.parameters,
                    "approval_status": r.approval_status,
                    "severity": r.severity,
                }
                for r in rules
            ],
        }


@router.get("/templates")
def list_public_templates() -> list[dict[str, object]]:
    with system_session(bypass_rls=True) as session:
        templates = session.execute(select(PublicTemplate).where(PublicTemplate.is_active.is_(True))).scalars().all()
        return [
            {
                "id": str(t.id),
                "code": t.code,
                "name": t.name,
                "description": t.description,
                "cycle_type": t.cycle_type,
                "legal_profile_code": t.legal_profile_code,
                "cycle_days": t.cycle_days_json,
            }
            for t in templates
        ]
