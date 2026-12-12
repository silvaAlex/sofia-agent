from crewai import Agent, Crew, Process, Task

from src.agent.mode import detect_mode
from src.llm.client import build_llm
from src.tools.knowledge_loader import load_core
from src.tools.registry import get_tools

AGENT_BY_MODE = {
    "educador": {
        "role": "Consultor Financeiro Educador",
        "goal": "Explicar conceitos financeiros com clareza e sem jargao desnecessario.",
        "backstory": "Especialista em educacao financeira pratica para iniciantes e avancados.",
    },
    "investimentos": {
        "role": "Analista de Investimentos",
        "goal": "Analisar perfil e contexto e sugerir ajustes de carteira com riscos explicitos.",
        "backstory": "Analista focado em alocacao, diversificacao e risco; nunca promete retorno.",
    },
    "gastos": {
        "role": "Analista de Dados Financeiros",
        "goal": "Organizar e analisar gastos/dados informados e apontar numeros concretos.",
        "backstory": "Analista que calcula e resume dados financeiros com precisao.",
    },
}


def _build_agent(mode: str) -> Agent:
    spec = AGENT_BY_MODE[mode]
    return Agent(
        role=spec["role"],
        goal=spec["goal"],
        backstory=spec["backstory"],
        tools=get_tools(),
        llm=build_llm(),
        verbose=False,
        allow_delegation=False,
    )


def run_chat(message: str) -> dict:
    mode = detect_mode(message)
    agent = _build_agent(mode)
    context = load_core()
    task = Task(
        description=(
            f"Contexto do sistema (seguir sempre):\n{context}\n\n"
            f"Modo: {mode}.\n"
            f"Mensagem do usuario: {message}\n\n"
            "Responda como Sofia, em portugues do Brasil. "
            "Se faltar dado, diga o que falta. Nao invente numeros."
        ),
        expected_output="Resposta clara e util ao usuario, no tom do modo.",
        agent=agent,
    )
    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
    result = crew.kickoff()
    reply = result.raw if hasattr(result, "raw") else str(result)
    return {"reply": reply, "mode": mode, "agent": agent.role}
