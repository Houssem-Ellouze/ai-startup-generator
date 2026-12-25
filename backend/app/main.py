import logging
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Response
from pydantic import BaseModel, EmailStr, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .agents import AGENTS, run_agent
from .core import Base, Generation, Project, Session, User, current_user, engine, get_db, hasher, token_for
from .pdf import build_pdf

running: set[int] = set()


@asynccontextmanager
async def lifespan(_):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="AI Startup Generator", lifespan=lifespan)


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class NewProject(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    idea: str = Field(min_length=10, max_length=3000)


@app.post("/auth/register", status_code=201)
async def register(body: Credentials, db: AsyncSession = Depends(get_db)):
    user = User(email=body.email.lower(), password_hash=hasher.hash(body.password))
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        raise HTTPException(409, "Email déjà utilisé")
    return {"token": token_for(user.id)}


@app.post("/auth/login")
async def login(body: Credentials, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not hasher.verify(body.password, user.password_hash):
        raise HTTPException(401, "Email ou mot de passe incorrect")
    return {"token": token_for(user.id)}


async def owned(pid: int, uid: int = Depends(current_user), db: AsyncSession = Depends(get_db)) -> Project:
    project = await db.get(Project, pid)
    if not project or project.user_id != uid:
        raise HTTPException(404, "Projet introuvable")
    return project


async def generations(db: AsyncSession, pid: int):
    return (await db.scalars(select(Generation).where(Generation.project_id == pid).order_by(Generation.id))).all()


@app.get("/projects")
async def list_projects(uid: int = Depends(current_user), db: AsyncSession = Depends(get_db)):
    return (await db.scalars(select(Project).where(Project.user_id == uid).order_by(Project.id.desc()))).all()


@app.post("/projects", status_code=201)
async def create_project(body: NewProject, uid: int = Depends(current_user), db: AsyncSession = Depends(get_db)):
    project = Project(user_id=uid, **body.model_dump())
    db.add(project)
    await db.commit()
    return {"id": project.id, "title": project.title, "idea": project.idea}


@app.get("/projects/{pid}/generations")
async def list_generations(project: Project = Depends(owned), db: AsyncSession = Depends(get_db)):
    return await generations(db, project.id)


async def work(gid: int):
    try:
        async with Session() as db:
            gen = await db.get(Generation, gid)
            project = await db.get(Project, gen.project_id)
            context = {g.type: g.content for g in await generations(db, project.id) if g.content and g.id != gid}
        try:
            content, error = await run_agent(gen.type, project.idea, context), None
        except Exception:
            logging.exception("Génération %s échouée", gid)
            content, error = None, "La génération a échoué. Réessayez."
        async with Session() as db:
            gen = await db.get(Generation, gid)
            gen.status = "error" if error else "done"
            gen.content = content or gen.content
            gen.error = error
            await db.commit()
    finally:
        running.discard(gid)


@app.post("/projects/{pid}/generations/{kind}", status_code=202)
async def generate(kind: str, tasks: BackgroundTasks, project: Project = Depends(owned), db: AsyncSession = Depends(get_db)):
    if kind not in AGENTS:
        raise HTTPException(404, "Type inconnu")
    gen = await db.scalar(select(Generation).where(Generation.project_id == project.id, Generation.type == kind))
    if gen and gen.id in running:
        raise HTTPException(409, "Génération déjà en cours")
    if not gen:
        gen = Generation(project_id=project.id, type=kind)
        db.add(gen)
    gen.status, gen.error = "pending", None
    await db.commit()
    running.add(gen.id)
    tasks.add_task(work, gen.id)
    return {"id": gen.id}


@app.put("/projects/{pid}/generations/{kind}")
async def edit(kind: str, content: dict, project: Project = Depends(owned), db: AsyncSession = Depends(get_db)):
    gen = await db.scalar(select(Generation).where(Generation.project_id == project.id, Generation.type == kind))
    if not gen or gen.id in running:
        raise HTTPException(409, "Contenu non modifiable pour le moment")
    try:
        gen.content = AGENTS[kind][0].model_validate(content).model_dump()
    except ValidationError:
        raise HTTPException(422, "Structure invalide")
    gen.status, gen.error = "done", None
    await db.commit()
    return gen


@app.get("/projects/{pid}/pdf")
async def export(project: Project = Depends(owned), db: AsyncSession = Depends(get_db)):
    titles = {"idea": "Analyse et SWOT", "canvas": "Business Model Canvas", "roadmap": "Roadmap"}
    sections = [(titles[g.type], g.content) for g in await generations(db, project.id) if g.content]
    return Response(build_pdf(project.title, sections), media_type="application/pdf")
