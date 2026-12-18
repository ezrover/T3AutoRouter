# Appended to the launcher by pack.py. Normal provider arguments pass through.
def router_command():
    archive = Path(sys.argv[0]).resolve()
    with zipfile.ZipFile(archive) as z:
        meta = json.loads(z.read("meta.json"))
    root = Path(os.environ.get("AGENT_HARNESS_HOME", Path.home() / ".agent-harness"))
    bundle = root / meta["name"] / "builds" / meta["digest"]
    install(archive, bundle)
    sys.path.insert(0, str(bundle / "plugin/skills/t3-router"))
    sys.dont_write_bytecode = True
    import t3route
    args = sys.argv[2:]
    if sys.argv[1] == "--router-swarm":
        if not args or len(args) > 2 or (len(args) == 2 and args[1] != "--run"):
            sys.exit("Use --router-swarm swarm.json [--run]")
        import swarm
        sys.exit(swarm.main(args[0], args[1:] == ["--run"]))
    if sys.argv[1] == "--router-engine":
        if len(args) == 1 and args[0] in ("start", "status", "stop"):
            print(t3route.engine_command(args[0]))
            return
        if args == ["local"]:
            config = {"url": "local", "model": ""}
        elif len(args) == 2:
            config = dict(url=args[0], model=args[1])
            os.environ.update(T3_ROUTER_EMBED_URL=args[0], T3_ROUTER_EMBED_MODEL=args[1])
            t3route.external()
            t3route.classify("Check the embedding connection")
        else:
            sys.exit("Use --router-engine start, status, stop, local or URL MODEL_ID")
        t3route.CACHE.mkdir(parents=True, exist_ok=True)
        with t3route.atomic_output(t3route.CACHE / "engine.json") as f:
            f.write_text(json.dumps(config))
        print("Saved embedding engine", config["url"])
    else:
        if len(args) != 1:
            sys.exit("Use --router-check 'your task'")
        print(t3route.describe(t3route.decide(args[0], strict=True)))


if sys.argv[1:2] in (["--router-check"], ["--router-engine"], ["--router-swarm"]):
    try:
        router_command()
    except Exception as exc:
        sys.exit(f"Router check failed: {exc}")
else:
    main()
