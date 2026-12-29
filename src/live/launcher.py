"""Configure the model and run the agent from the rescue image."""
import shutil
from contextlib import nullcontext

from ai_agent.agent import run_agent
from model.client import configure_llm
from model.server import local_server
from .network.api import check_api
from .network.menu import network_menu
from .storage import RAM, model_config, target_path

MODEL = "/var/lib/alt-ai-rescue/models/model.gguf"


def prepare_weights():
    # Reading weights from /target would prevent remounting it for repair.
    weights = RAM / "model.gguf"
    if weights.is_file():
        return weights

    source = target_path(MODEL)
    if not source.is_file():
        raise RuntimeError(f"No weights in {RAM} or on target")
    if shutil.disk_usage(RAM).free < source.stat().st_size + 128 * 1024**2:
        raise RuntimeError("Not enough space in live tmpfs to stage GGUF")

    temporary = RAM / "model.gguf.part"
    try:
        shutil.copyfile(source, temporary)
        temporary.replace(weights)
    finally:
        temporary.unlink(missing_ok=True)
    return weights


def launch_agent(findings, repair_context):
    settings = configure_llm(model_config(installed=True))
    if settings["local"]:
        server = local_server(settings["model"], prepare_weights(), RAM / "llama.log")
    else:
        while not check_api(settings["url"]):
            choice = input("Retry [r], network settings [8] or Enter to cancel: ").strip()
            if choice == "8":
                network_menu(installed=True)
            elif choice != "r":
                return
        print(f"Findings and command output will go to {settings['url'].split('?')[0]}")
        if input("Send diagnostics [y/N]? ").strip().lower() != "y":
            return
        server = nullcontext()

    with server:
        return run_agent(str(findings), repair_context)
