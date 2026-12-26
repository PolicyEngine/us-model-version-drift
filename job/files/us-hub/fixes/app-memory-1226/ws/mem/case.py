"""One worker container's life, in one process: load the models, warm up, then answer some calls.
It prints memory, time and counts only. Every step is the simulation service's own function."""
import collections, contextlib, gc, json, logging, os, pathlib, sys, time, traceback

spec = json.loads(sys.argv[1])
notes = []


class Keep(logging.Handler):
    def emit(self, record):
        if record.levelno >= logging.WARNING and len(notes) < 8:
            notes.append(f"{record.name.split('.')[-1]}: {record.getMessage()[:220]}")


logging.basicConfig(level=logging.INFO, handlers=[Keep()])


def memory():
    out = {}
    for line in open("/proc/self/status"):
        name, _, rest = line.partition(":")
        if name in ("VmRSS", "VmHWM", "RssAnon", "RssFile"):
            out[name] = int(rest.split()[0])
    return out


gib = lambda kib: round(kib / 1048576, 3)


class Meter:
    """Peak resident memory (VmHWM) of each stage: the mark is set back at every stage boundary."""

    def __init__(self):
        self.stack, self.stages, self.peak, self.context = ["other"], collections.OrderedDict(), 0, {}
        self.reset()

    def reset(self):
        with open("/proc/self/clear_refs", "w") as handle:
            handle.write("5")

    def cut(self):
        high = memory()["VmHWM"]
        self.peak = max(self.peak, high)
        name = self.stack[-1]
        self.stages[name] = max(self.stages.get(name, 0), high)
        self.reset()

    @contextlib.contextmanager
    def span(self, name, *_args, **_kwargs):
        self.cut(); self.stack.append(str(name)); start = time.monotonic()
        try:
            yield self
        finally:
            self.cut(); self.stack.pop()
            self.seconds[str(name)] = round(self.seconds.get(str(name), 0) + time.monotonic() - start, 1)

    operation = span
    seconds = {}

    def set_context(self, **items):
        self.context.update({k: v for k, v in items.items() if k in ("baseline_artifact", "cache_outcome", "dataset_source")})

    def capture_context(self):
        return {}

    def __getattr__(self, name):
        return lambda *a, **k: None


def say(**items):
    print("CASE " + json.dumps({"id": spec["id"], **items}), flush=True)


def use_file():
    """Point the certified manifest, in memory only, at the file under test."""
    if not os.environ.get("MEM_SHA"):
        return False
    from policyengine.provenance.manifest import get_release_manifest
    manifest = get_release_manifest("us")
    reference = manifest.datasets[manifest.default_dataset]
    changed = reference.sha256 != os.environ["MEM_SHA"]
    if changed:
        object.__setattr__(reference, "sha256", os.environ["MEM_SHA"])
    return changed


CTC = "gov.irs.credits.ctc.amount.base[0].amount"
LSR = "gov.simulation.labor_supply_responses.elasticities"


def reform_of(kind, number):
    values = {CTC: 2600 + 100 * number}
    if "lsr" in kind:
        values[f"{LSR}.income"] = -0.05
        values[f"{LSR}.substitution.all"] = 0.25
    return values


def call_v2(call, number):
    from policyengine_simulation_executor import run_execution
    from policyengine_simulation_executor.prebuilt_cache import planned_simulations
    from policyengine_simulation_executor.run_execution.segment_contracts import SegmentInput
    from src.modal.v2_snapshot_warm_up import _planned_with_reform
    baseline, reform = planned_simulations.planned_pair(call["year"])
    simulation = baseline if call["side"] == "baseline" else _planned_with_reform(reform, reform_of(call["side"], number))
    if "cliff" in call["side"]:  # planned as run_execution.cliff_results plans a cliff calculation
        from policyengine_simulation_contract.run_contracts import SimulationExecutionInput
        from policyengine_simulation_executor.run_execution import output_planning
        bare = SimulationExecutionInput.model_validate(simulation.model_dump(mode="json", exclude={"output_plan"}))
        simulation = output_planning.plan_simulation_input(bare, output_planning.resolve_cliff_output_plan(bare))
    segment = SegmentInput(simulation=simulation, segment_index=0, region_codes=tuple(call["codes"]))
    payload = segment.model_dump(mode="python")

    def go(meter):
        return run_execution.calculate_segment(payload, runtime=meter).model_dump(mode="python")

    def count(result):
        from policyengine_simulation_executor.run_files import deserialize_simulation_frames
        frames = deserialize_simulation_frames(result["parquet_payload"])
        return {"households": len(frames["household"]), "persons": len(frames["person"])}

    return go, count


def call_v1(call, number):
    from policyengine_simulation_executor.simulation_runtime import run_simulation_impl
    period = f"{call['year']}-01-01.2100-12-31"
    params = {"country": "us", "scope": "macro", "region_group": list(call["codes"]), "time_period": call["year"], "_emit_microdata": True,
              "reform": {name: {period: value} for name, value in reform_of(call["side"], number).items()}}
    if "cliff" in call["side"]:
        params["include_cliffs"] = True
    return (lambda meter: run_simulation_impl(params, runtime=meter)), (lambda result: {})


def main():
    begin = time.monotonic()
    from src.modal.country_model_preload import preload_country_models
    app = spec["app"]
    import inspect
    countries = ("us", "uk") if app == "v1" else ("us",)
    preload_country_models(*([countries] if inspect.signature(preload_country_models).parameters else []))
    from policyengine.tax_benefit_models import us
    certified = getattr(us.model, "data_certification", None) is not None
    changed = use_file()
    preloaded = memory()
    say(step="preload", rss_gib=gib(preloaded["VmRSS"]), peak_gib=gib(preloaded["VmHWM"]), seconds=round(time.monotonic() - begin, 1),
        certified=certified, file_put_in_place_of_default=changed, uk_loaded="policyengine_uk" in sys.modules,
        uk_model_object="policyengine.tax_benefit_models.uk" in sys.modules, notes=notes[:])
    notes.clear()
    if spec.get("build") and spec.get("old"):  # release 0.26.2 keeps the year files in the data folder itself
        meter, start = Meter(), time.monotonic()
        us.ensure_datasets(years=spec["build"], data_folder=os.environ["POLICYENGINE_DATA_FOLDER"])
        meter.cut()
        path = next(pathlib.Path(os.environ["POLICYENGINE_DATA_FOLDER"]).glob(f"*_year_{spec['build'][0]}.h5"))
        say(step="year file alone", year=spec["build"][0], peak_gib=gib(meter.peak), rss_after_gib=gib(memory()["VmRSS"]), seconds=round(time.monotonic() - start, 1),
            file=str(path), folder=".", year_file_mb=round(path.stat().st_size / 1e6), notes=notes[:])
        return
    if spec.get("build"):
        from policyengine_simulation_executor.prebuilt_cache.levels import DatasetLevel, prebuilt_for
        handler = prebuilt_for("us").handlers[DatasetLevel.NATIONAL]
        for year in spec["build"]:
            meter, start = Meter(), time.monotonic()
            targets = handler.year_file_targets(year)
            written = handler.write_year_files(year, targets, pathlib.Path("/w/tmp"))
            meter.cut(); after = memory()
            for target, path in written.items():
                say(step="year file alone", year=year, peak_gib=gib(meter.peak), rss_after_gib=gib(after["VmRSS"]), seconds=round(time.monotonic() - start, 1),
                    file=str(path), folder=target.folder, year_file_mb=round(path.stat().st_size / 1e6), notes=notes[:])
        return
    if spec.get("warm", True):
        meter, start = Meter(), time.monotonic()
        os.environ["MODAL_ENABLE_SNAP_RESTORE"] = "1"
        if app == "v1":
            from src.modal.snapshot_warm_up import warm_up_first_calculation
            warm_up_first_calculation()
        else:
            from src.modal.v2_snapshot_warm_up import warm_up_first_calculation
            warm_up_first_calculation(("us",))
        meter.cut()
        say(step="warm-up", peak_gib=gib(meter.peak), rss_after_gib=gib(memory()["VmRSS"]), seconds=round(time.monotonic() - start, 1), notes=notes[:])
        notes.clear()
    for number, call in enumerate(spec["calls"], 1):
        go, count = (call_v1 if app == "v1" else call_v2)(call, number)
        gc.collect()
        before = memory()["VmRSS"]
        meter = Meter(); meter.seconds = {}
        start = time.monotonic()
        result = go(meter)
        seconds = round(time.monotonic() - start, 1)
        meter.cut(); after = memory()
        counts = count(result)
        del result, go
        top = sorted(meter.stages.items(), key=lambda item: -item[1])[:4]
        say(step="call", number=number, app=app, side=call["side"], year=call["year"], group=call["name"], **counts, peak_gib=gib(meter.peak),
            rss_before_gib=gib(before), rss_after_gib=gib(after["VmRSS"]), seconds=seconds, context=meter.context,
            stage_peaks={name: gib(value) for name, value in top}, stage_seconds={k: v for k, v in meter.seconds.items() if v >= 3}, notes=notes[:])
        notes.clear()


try:
    main()
except BaseException as error:
    text = traceback.format_exc()
    say(step="FAILED", error=type(error).__name__, peak_gib=gib(memory()["VmHWM"]), notes=notes[-4:])
    print("\n".join(line[:300] for line in text.splitlines()[-24:]), flush=True)
    sys.exit(1)
