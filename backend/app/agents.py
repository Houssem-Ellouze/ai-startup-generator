import json
import os

from openai import AsyncOpenAI
from pydantic import BaseModel


class Idea(BaseModel):
    secteur: str
    public_cible: list[str]
    proposition_de_valeur: str
    forces: list[str]
    faiblesses: list[str]
    opportunites: list[str]
    menaces: list[str]


class Canvas(BaseModel):
    segments_clients: list[str]
    propositions_de_valeur: list[str]
    canaux: list[str]
    relations_clients: list[str]
    sources_de_revenus: list[str]
    ressources_cles: list[str]
    activites_cles: list[str]
    partenaires_cles: list[str]
    structure_de_couts: list[str]


class Phase(BaseModel):
    nom: str
    duree: str
    objectifs: list[str]
    livrables: list[str]


class Roadmap(BaseModel):
    phases: list[Phase]


AGENTS = {
    "idea": (Idea, "Analyse l'idée et produis un SWOT."),
    "canvas": (Canvas, "Construis le Business Model Canvas."),
    "roadmap": (Roadmap, "Propose une roadmap en 7 phases, de la validation à la croissance."),
}


async def run_agent(kind: str, idea: str, context: dict) -> dict:
    schema, task = AGENTS[kind]
    async with AsyncOpenAI(timeout=120) as client:
        r = await client.responses.parse(
            model=os.environ["OPENAI_MODEL"],
            instructions=f"Tu es un consultant en startups. Réponds en français. N'invente pas de chiffres. {task}",
            input=json.dumps({"idee": idea, "analyses_precedentes": context}, ensure_ascii=False),
            text_format=schema,
        )
    if r.output_parsed is None:
        raise ValueError("Réponse vide")
    return r.output_parsed.model_dump()
