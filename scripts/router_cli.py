# Appended to the launcher by pack.py. Normal provider arguments pass through.
def _load_router_bundle():
    archive = Path(sys.argv[0]).resolve()
    with zipfile.ZipFile(archive) as z:
        meta = json.loads(z.read("meta.json"))
    root = Path(os.environ.get("AGENT_HARNESS_HOME", Path.home() / ".agent-harness"))
    bundle = root / meta["name"] / "builds" / meta["digest"]
    install(archive, bundle)
    sys.path.insert(0, str(bundle / "plugin/skills/t3-router"))
    sys.dont_write_bytecode = True


def router_command():
    _load_router_bundle()
    import engine, t3route
    is_acp_alias = Path(sys.argv[0]).name.startswith("t3-router-acp")
    if is_acp_alias or sys.argv[1:2] == ["--router-acp"]:
        extra = sys.argv[1:] if is_acp_alias else sys.argv[2:]
        if extra:
            sys.exit("t3-router-acp takes no arguments; use t3-router for CLI commands")
        import acp_server
        acp_server.serve()
        return
    args = sys.argv[2:]
    if sys.argv[1] == "--router-swarm":
        if not args or len(args) > 2 or (len(args) == 2 and args[1] != "--run"):
            sys.exit("Use --router-swarm swarm.json [--run]")
        import swarm
        sys.exit(swarm.main(args[0], args[1:] == ["--run"]))
    if sys.argv[1] == "--router-engine":
        if len(args) == 1 and args[0] in ("start", "status", "stop"):
            print(engine.engine_command(args[0]))
            return
        if args == ["local"]:
            config = {"url": "local", "model": ""}
        elif len(args) == 2:
            config = dict(url=args[0], model=args[1])
            os.environ.update(T3_ROUTER_EMBED_URL=args[0], T3_ROUTER_EMBED_MODEL=args[1])
            engine.external()
            t3route.classify("Check the embedding connection")
        else:
            sys.exit("Use --router-engine start, status, stop, local or URL MODEL_ID")
        engine.CACHE.mkdir(parents=True, exist_ok=True)
        with engine.atomic_output(engine.CACHE / "engine.json") as f:
            f.write_text(json.dumps(config))
        print("Saved embedding engine", config["url"])
    else:
        as_json = False
        if args and args[0] == "--json":
            as_json = True
            args = args[1:]
        if len(args) != 1:
            sys.exit("Use --router-check [--json] 'your task'")
        decision = t3route.decide(args[0], strict=True)
        if as_json:
            print(json.dumps(t3route.decision_json(decision)))
        else:
            print(t3route.describe(decision))


if Path(sys.argv[0]).name.startswith("t3-router-acp") or sys.argv[1:2] in (
    ["--router-acp"],
    ["--router-check"],
    ["--router-engine"],
    ["--router-swarm"],
):
    try:
        router_command()
    except Exception as exc:
        sys.exit(f"Router command failed: {exc}")
else:
    main()
