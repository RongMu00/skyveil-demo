import httpx
import json
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.columns import Columns
from rich import print as rprint
from rich.rule import Rule
from rich.text import Text

console = Console()
BASE_URL = "http://localhost:8000/api"

# ── Step 1: Select Session ──────────────────────────

def select_session() -> str:
    response = httpx.get(f"{BASE_URL}/sessions")
    sessions = response.json()["sessions"]

    console.print(Rule("[bold blue]Skyveil Order Panel Demo[/bold blue]"))
    console.print()

    table = Table(title="Available Sessions", show_header=True)
    table.add_column("No.", style="cyan", width=6)
    table.add_column("Session ID", style="white")

    for i, s in enumerate(sessions, 1):
        table.add_row(str(i), s)

    console.print(table)
    console.print()

    choice = Prompt.ask(
        "Select session number",
        choices=[str(i) for i in range(1, len(sessions) + 1)]
    )
    return sessions[int(choice) - 1]

# ── Step 2: Select Model ────────────────────────────

def select_model(session_id: str) -> str:
    console.print()
    console.print(Rule("[bold blue]Select 3D Model[/bold blue]"))
    console.print()

    response = httpx.get(f"{BASE_URL}/sessions/{session_id}/models")
    if response.status_code != 200:
        console.print(f"[red]Error fetching models: {response.json()['detail']}[/red]")
        raise SystemExit(1)
    session_info = response.json()
    models = session_info["models"]
    model_ids = [m["model_id"] for m in models]
    available_str = ", ".join(model_ids) if model_ids else "None found"

    console.print(
        Panel(
            f"Session: [cyan]{session_id}[/cyan]\n\n"
            "Enter the model ID shown in the Skyveil Control Panel.\n"
            f"Available models: [yellow]{available_str}[/yellow]",
            title="Model Selection"
        )
    )
    console.print()
    model_id = Prompt.ask("Enter Model ID")
    return model_id.strip().upper()

# ── Step 3: Fetch Order Panel ───────────────────────

def fetch_order_panel(session_id: str, model_id: str) -> dict:
    console.print()
    console.print("[dim]Analyzing conversation history and 3D model...[/dim]")
    console.print()

    response = httpx.post(
        f"{BASE_URL}/order-panel",
        json={"session_id": session_id, "selected_model_id": model_id},
        timeout=60.0
    )

    if response.status_code != 200:
        console.print(f"[red]Error: {response.json()['detail']}[/red]")
        raise SystemExit(1)

    return response.json()

# ── Step 4: Display Design Info ─────────────────────

# def display_design_info(panel_data: dict):
#     console.print(Rule("[bold green]Design Summary[/bold green]"))
#     console.print()

#     # Design summary
#     console.print(Panel(
#         f"[bold]{panel_data['design_summary']}[/bold]\n\n"
#         f"Model ID:  [cyan]{panel_data['model_id']}[/cyan]\n"
#         f"Round:     [cyan]{panel_data['round_num']}[/cyan]\n"
#         f"Image:     [dim]{panel_data['selected_image']}[/dim]\n"
#         f"3D Model:  [dim]{panel_data['model_file']}[/dim]",
#         title="✦ Your Design",
#         border_style="green"
#     ))

#     # Geometry info
#     if panel_data.get("geometry"):
#         g = panel_data["geometry"]
#         geo_table = Table(show_header=False, box=None, padding=(0, 2))
#         geo_table.add_column("Property", style="dim")
#         geo_table.add_column("Value", style="white")
#         geo_table.add_row("Shape Profile", g["shape_profile"].replace("_", " ").title())
#         geo_table.add_row("Structural Form", g["structural_form"].replace("_", " ").title())
#         geo_table.add_row("Detail Level", g["detail_level"].title())
#         geo_table.add_row("Height/Width Ratio", str(g["height_to_width"]))

#         console.print(Panel(geo_table, title="3D Model Analysis", border_style="dim"))

#     console.print()

def display_design_info(panel_data: dict):
    console.print(Rule("[bold green]Design Summary[/bold green]"))
    console.print()

    jewelry_type = panel_data["selection_options"]["jewelry_type"]
    
    # Jewelry type specific icon and label
    type_display = {
        "necklace":  "◈  Necklace",
        "ring":      "◉  Ring",
        "earring":   "◇  Earring",
        "bracelet":  "◎  Bracelet"
    }.get(jewelry_type, jewelry_type.title())

    console.print(Panel(
        f"[bold cyan]{type_display}[/bold cyan]\n\n"
        f"[bold]{panel_data['design_summary']}[/bold]\n\n"
        f"Model ID:  [cyan]{panel_data['model_id']}[/cyan]\n"
        f"Round:     [cyan]{panel_data['round_num']}[/cyan]\n"
        f"Image:     [dim]{panel_data['selected_image']}[/dim]\n"
        f"3D Model:  [dim]{panel_data['model_file']}[/dim]",
        title="✦ Your Design",
        border_style="green"
    ))

    if panel_data.get("geometry"):
        g = panel_data["geometry"]
        geo_table = Table(show_header=False, box=None, padding=(0, 2))
        geo_table.add_column("Property", style="dim")
        geo_table.add_column("Value", style="white")
        geo_table.add_row("Shape Profile",       g["shape_profile"].replace("_", " ").title())
        geo_table.add_row("Structural Form",     g["structural_form"].replace("_", " ").title())
        geo_table.add_row("Detail Level",        g["detail_level"].title())
        geo_table.add_row("Height/Width Ratio",  str(g["height_to_width"]))
        console.print(Panel(geo_table, title="3D Model Analysis", border_style="dim"))

    console.print()

# ── Step 5: Display Spec ────────────────────────────

def display_spec(spec: dict):
    console.print(Rule("[bold blue]AI Extracted Specification[/bold blue]"))
    console.print()

    table = Table(show_header=True, header_style="bold blue")
    table.add_column("Field", style="white", width=25)
    table.add_column("Value", style="cyan", width=20)
    table.add_column("Confidence", style="white", width=12)
    table.add_column("Source", style="dim", width=15)

    fields = [
        "jewelry_type", "center_stone_category",
        "metal_family", "style", "design_pattern"
    ]

    state_colors = {
        "confirmed": "green",
        "suggested": "yellow",
        "unknown":   "red"
    }

    for field in fields:
        if field in spec:
            f = spec[field]
            state = f.get("state", "unknown")
            color = state_colors.get(state, "white")
            value = f.get("value") or "[dim]not found[/dim]"
            table.add_row(
                field.replace("_", " ").title(),
                str(value),
                f"[{color}]{state}[/{color}]",
                f.get("source") or "-"
            )

    console.print(table)
    console.print(
        f"\nOverall Confidence: [bold cyan]{spec['confidence']}[/bold cyan]"
    )
    console.print()

# ── Step 6: Collect User Selections ─────────────────

def collect_selections(questions: list) -> dict:
    console.print(Rule("[bold yellow]Material Selection[/bold yellow]"))
    console.print()

    state_labels = {
        "confirmed": "[green]✓ confirmed[/green]",
        "suggested": "[yellow]~ suggested[/yellow]",
        "unknown":   "[red]? please select[/red]"
    }

    answers = {}

    for q in questions:
        if q["type"] == "multi_select":
            answers[q["id"]] = collect_multi_select(q, state_labels)
        else:
            answers[q["id"]] = collect_single_select(q, state_labels)

        console.print()

    return answers

def collect_single_select(q: dict, state_labels: dict) -> str:
    state   = q.get("pre_selected_state", "unknown")
    label   = state_labels.get(state, "")
    options = q["options"]

    # Build display
    console.print(f"[bold]{q['label']}[/bold]  {label}")

    if q.get("source"):
        console.print(f"  [dim]Source: {q['source']}[/dim]")

    # Show numbered options
    for i, opt in enumerate(options, 1):
        if opt == q.get("pre_selected"):
            console.print(f"  [green]{i}. {opt} ← pre-selected[/green]")
        else:
            console.print(f"  {i}. {opt}")

    # Default to pre_selected if available
    default_idx = None
    if q.get("pre_selected") and q["pre_selected"] in options:
        default_idx = str(options.index(q["pre_selected"]) + 1)

    prompt_text = f"Choose 1-{len(options)}"
    if default_idx:
        prompt_text += f" [default: {default_idx}]"

    while True:
        choice = Prompt.ask(prompt_text, default=default_idx or "")
        if choice.isdigit() and 1 <= int(choice) <= len(options):
            selected = options[int(choice) - 1]
            console.print(f"  [cyan]Selected: {selected}[/cyan]")
            return selected
        console.print("  [red]Invalid choice, try again[/red]")

def collect_multi_select(q: dict, state_labels: dict) -> list:
    state = q.get("pre_selected_state", "unknown")
    label = state_labels.get(state, "")
    options = q["options"]

    console.print(f"[bold]{q['label']}[/bold]  {label}")
    console.print("  [dim]Enter numbers separated by commas, or press Enter to skip[/dim]")

    for i, opt in enumerate(options, 1):
        console.print(f"  {i}. {opt}")

    choice = Prompt.ask("Choose (e.g. 1,3) or Enter to skip", default="")

    if not choice.strip():
        return []

    selected = []
    for c in choice.split(","):
        c = c.strip()
        if c.isdigit() and 1 <= int(c) <= len(options):
            selected.append(options[int(c) - 1])

    if selected:
        console.print(f"  [cyan]Selected: {', '.join(selected)}[/cyan]")
    return selected

# ── Step 7: Fetch Price Estimate ────────────────────

def fetch_price(session_id: str, model_id: str, jewelry_type: str, answers: dict) -> dict:
    console.print()
    console.print("[dim]Calculating price...[/dim]")

    response = httpx.post(
        f"{BASE_URL}/price-estimate",
        json={
            "session_id":   session_id,
            "model_id":     model_id,
            "jewelry_type": jewelry_type,
            "answers":      answers
        },
        timeout=30.0
    )

    if response.status_code != 200:
        console.print(f"[red]Error: {response.json()['detail']}[/red]")
        raise SystemExit(1)

    return response.json()

# ── Step 8: Display Price ───────────────────────────

# def display_price(price: dict):
#     console.print()
#     console.print(Rule("[bold green]Price Estimate[/bold green]"))
#     console.print()

#     table = Table(show_header=False, box=None, padding=(0, 4))
#     table.add_column("Item", style="white", width=25)
#     table.add_column("Amount", style="cyan", justify="right", width=12)

#     table.add_row("Base Price (metal)",  f"${price['base_price']:.2f}")
#     table.add_row("Stone Cost",          f"${price['stone_cost']:.2f}")
#     table.add_row("Finish",              f"${price['finish_cost']:.2f}")
#     table.add_row("Tax",                 f"${price['tax']:.2f}")
#     table.add_row("─" * 20,             "─" * 10)
#     table.add_row(
#         "[bold]Total[/bold]",
#         f"[bold green]${price['total']:.2f}[/bold green]"
#     )

#     console.print(Panel(table, title="Price Breakdown", border_style="green"))
#     console.print()

def display_price(price: dict, jewelry_type: str):
    console.print()
    console.print(Rule("[bold green]Price Estimate[/bold green]"))
    console.print()

    table = Table(show_header=False, box=None, padding=(0, 4))
    table.add_column("Item", style="white", width=25)
    table.add_column("Amount", style="cyan", justify="right", width=12)

    table.add_row("Base Price (metal)", f"${price['base_price']:.2f}")
    table.add_row("Stone Cost",         f"${price['stone_cost']:.2f}")
    table.add_row("Finish",             f"${price['finish_cost']:.2f}")

    # Type-specific line items
    if jewelry_type == "necklace":
        table.add_row("Chain",          f"${price.get('chain_cost', 0):.2f}")
    elif jewelry_type == "ring":
        table.add_row("Ring",       f"${price.get('ring_cost', 0):.2f}")
    elif jewelry_type == "bracelet":
        table.add_row("Bracelet",       f"${price.get('bracelet_cost', 0):.2f}")
    # earring has no extra component

    if price.get("constraint_cost", 0) > 0:
        table.add_row("Special Requirements", f"${price['constraint_cost']:.2f}")

    table.add_row("Tax",                f"${price['tax']:.2f}")
    table.add_row("─" * 20,            "─" * 10)
    table.add_row(
        "[bold]Total[/bold]",
        f"[bold green]${price['total']:.2f}[/bold green]"
    )

    console.print(Panel(table, title="Price Breakdown", border_style="green"))
    console.print()

# ── Step 9: Final Decision ──────────────────────────

def final_decision():
    console.print(Rule("[bold]Your Decision[/bold]"))
    console.print()

    confirm = Confirm.ask("Would you like to place this order?")

    if confirm:
        console.print()
        console.print(Panel(
            "[bold green]✓ Order confirmed![/bold green]\n\n"
            "Your order has been received.\n"
            "Our team will contact you within 24 hours to confirm details.",
            border_style="green"
        ))
    else:
        console.print()
        console.print(Panel(
            "[yellow]No problem![/yellow]\n\n"
            "Contact our sales team for more assistance:\n"
            "[cyan]sales@skyveil.ai[/cyan]",
            title="Contact Sales",
            border_style="yellow"
        ))

# ── Main ────────────────────────────────────────────

def main():
    try:
        # Step 1: session
        session_id = select_session()

        # Step 2: model
        model_id = select_model(session_id)

        # Step 3: fetch panel data
        panel_data = fetch_order_panel(session_id, model_id)


        # Step 4: show design
        display_design_info(panel_data)

        # Step 5: show spec
        display_spec(panel_data["spec"])

        # Step 6: collect selections
        questions = panel_data["selection_options"]["questions"]
        jewelry_type = panel_data["selection_options"]["jewelry_type"]
        answers = collect_selections(questions)

        # Step 7: fetch price
        price = fetch_price(session_id, model_id, jewelry_type, answers)

        # Step 8: show price
        display_price(price, jewelry_type)

        # Step 9: decision
        final_decision()

    except KeyboardInterrupt:
        console.print("\n[dim]Demo cancelled.[/dim]")

if __name__ == "__main__":
    main()