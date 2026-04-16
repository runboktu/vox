from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(
    name="tts",
    help="🎙️ 文字转语音 CLI — 支持 zero-shot 音色克隆",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
console = Console()


@app.command()
def speak(
    text: Optional[str] = typer.Argument(None, help="要合成的文本"),
    file: Optional[Path] = typer.Option(None, "--file", "-F", help="从文件读取文本"),
    voice: Optional[str] = typer.Option(None, "--voice", "-v", help="音色名称"),
    ref_audio: Optional[Path] = typer.Option(
        None, "--ref-audio", help="参考音频（临时克隆）"
    ),
    ref_text: Optional[str] = typer.Option(None, "--ref-text", help="参考音频对应文本"),
    engine: Optional[str] = typer.Option(None, "--engine", "-e", help="TTS 引擎"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="输出文件路径"),
    format: str = typer.Option("wav", "--format", "-f", help="输出格式: wav/mp3/flac"),
    stream: bool = typer.Option(False, "--stream", "-s", help="流式输出到扬声器"),
    speed: float = typer.Option(1.0, "--speed", help="语速倍率 (0.5-2.0)"),
    language: Optional[str] = typer.Option(None, "--lang", "-l", help="语言代码"),
):
    from tts_cli.config import get_config
    from tts_cli.services.synthesizer import Synthesizer

    if text is None and file is None:
        console.print("[red]错误: 请提供文本或指定 --file[/red]")
        raise typer.Exit(1)

    if file:
        text = file.read_text(encoding="utf-8")

    config = get_config()

    if output is None:
        output = Path(f"output.{format}")

    synthesizer = Synthesizer(engine)

    if synthesizer.fallback_warning:
        console.print(f"[yellow]⚠ {synthesizer.fallback_warning}[/yellow]")

    with console.status(f"[bold green]正在合成语音 ({synthesizer.engine_name})..."):
        result = synthesizer.synthesize(
            text=text,
            output=output,
            voice=voice or config.default_voice,
            ref_audio=ref_audio,
            ref_text=ref_text,
            speed=speed,
            language=language,
            stream=stream,
        )

    console.print(f"[green]✓[/green] 语音已保存到: {result}")


@app.command()
def clone(
    name: Optional[str] = typer.Option(None, "--name", "-n", help="音色名称"),
    ref_audio: Optional[Path] = typer.Option(None, "--ref-audio", help="参考音频文件"),
    ref_text: Optional[str] = typer.Option(None, "--ref-text", help="参考音频对应文本"),
    list_voices: bool = typer.Option(
        False, "--list", "-l", help="列出已保存的克隆音色"
    ),
    delete: Optional[str] = typer.Option(None, "--delete", "-d", help="删除指定音色"),
):
    from tts_cli.services.cloner import Cloner

    cloner = Cloner()

    if list_voices:
        _print_cloned_voices(cloner)
        return

    if delete:
        try:
            cloner.delete_voice(delete)
            console.print(f"[green]✓[/green] 已删除音色: {delete}")
        except FileNotFoundError as e:
            console.print(f"[red]{e}[/red]")
            raise typer.Exit(1)
        return

    if not name or not ref_audio:
        console.print("[red]错误: 克隆音色需要 --name 和 --ref-audio[/red]")
        raise typer.Exit(1)

    with console.status("[bold green]正在创建克隆音色..."):
        try:
            profile = cloner.clone_voice(name, ref_audio, ref_text)
        except (FileNotFoundError, ValueError) as e:
            console.print(f"[red]{e}[/red]")
            raise typer.Exit(1)

    console.print(f"[green]✓[/green] 克隆音色已保存: {profile.name}")
    console.print(f"  参考音频: {profile.ref_audio_path}")


@app.command(name="list")
def list_cmd(
    engine: Optional[str] = typer.Option(None, "--engine", "-e", help="按引擎筛选"),
    cloned: bool = typer.Option(False, "--cloned", help="仅显示克隆音色"),
):
    from tts_cli.config import get_config
    from tts_cli.engines.registry import list_engines, get_engine
    from tts_cli.services.cloner import Cloner

    config = get_config()
    cloner = Cloner()

    if cloned:
        _print_cloned_voices(cloner)
        return

    table = Table(title="可用音色")
    table.add_column("名称", style="cyan")
    table.add_column("引擎", style="green")
    table.add_column("类型", style="yellow")
    table.add_column("说明")

    engines_to_list = [engine] if engine else list_engines()

    for eng_name in engines_to_list:
        eng_config = config.engines.get(eng_name, {})
        eng = get_engine(eng_name, eng_config)

        for v in eng.list_voices():
            table.add_row(
                v.name, v.engine, "克隆" if v.is_cloned else "预置", v.description or ""
            )

    console.print(table)
    console.print()
    _print_cloned_voices(cloner)


@app.command()
def config_cmd(
    action: str = typer.Argument("show", help="show / set"),
    key: Optional[str] = typer.Argument(None, help="配置键"),
    value: Optional[str] = typer.Argument(None, help="配置值"),
):
    from tts_cli.config import get_config, save_config

    cfg = get_config()

    if action == "show":
        console.print(cfg.model_dump_json(indent=2))
    elif action == "set":
        if not key or value is None:
            console.print("[red]用法: tts config set <key> <value>[/red]")
            raise typer.Exit(1)
        setattr(cfg, key, value)
        save_config(cfg)
        console.print(f"[green]✓[/green] {key} = {value}")
    else:
        console.print(f"[red]未知操作: {action}[/red]")


@app.command()
def download(
    engine_name: str = typer.Argument("cosyvoice", help="引擎名称"),
    version: str = typer.Option("3.0", "--version", help="模型版本"),
    directory: Optional[Path] = typer.Option(None, "--dir", help="存储目录"),
):
    from tts_cli.utils.download import download_cosyvoice_model

    if engine_name == "cosyvoice":
        download_cosyvoice_model(version, directory)
    else:
        console.print(f"[red]引擎 '{engine_name}' 不需要下载模型[/red]")


def _print_cloned_voices(cloner: "Cloner") -> None:
    from rich.table import Table

    profiles = cloner.list_cloned_voices()

    if not profiles:
        console.print("[dim]暂无克隆音色[/dim]")
        return

    table = Table(title="克隆音色")
    table.add_column("名称", style="cyan")
    table.add_column("引擎", style="green")
    table.add_column("参考文本", style="yellow")

    for p in profiles:
        table.add_row(p.name, p.engine, (p.ref_text or "")[:50])

    console.print(table)


if __name__ == "__main__":
    app()
