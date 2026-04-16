from pathlib import Path

from rich.console import Console

console = Console()

MODEL_IDS: dict[str, str] = {
    "3.0": "FunAudioLLM/Fun-CosyVoice3-0.5B-2512",
    "2.0": "FunAudioLLM/CosyVoice2-0.5B",
    "1.0": "FunAudioLLM/CosyVoice-300M",
}


def download_cosyvoice_model(
    version: str = "3.0", target_dir: Path | None = None
) -> Path:
    if version not in MODEL_IDS:
        raise ValueError(f"不支持版本: {version}，可用: {list(MODEL_IDS.keys())}")

    model_id = MODEL_IDS[version]
    target_dir = (target_dir or Path("~/.tts-cli/models/cosyvoice")).expanduser()
    target_dir.mkdir(parents=True, exist_ok=True)

    console.print(f"[bold]下载 CosyVoice {version} ({model_id})[/bold]")
    console.print(f"存储路径: {target_dir}")

    try:
        from modelscope import snapshot_download

        with console.status("[bold green]下载中..."):
            snapshot_download(model_id, local_dir=str(target_dir))

        console.print(f"[green]✓[/green] 模型下载完成: {target_dir}")
        return target_dir

    except ImportError:
        console.print("[yellow]modelscope 未安装，尝试 HuggingFace...[/yellow]")

    try:
        from huggingface_hub import snapshot_download as hf_download

        hf_download(model_id, local_dir=str(target_dir))
        console.print(f"[green]✓[/green] 模型下载完成: {target_dir}")
        return target_dir

    except ImportError:
        console.print(
            "[red]请安装 modelscope 或 huggingface_hub: pip install modelscope[/red]"
        )
        raise
