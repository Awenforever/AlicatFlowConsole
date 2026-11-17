        transport = None
        baud_errors: list[str] = []
        found_any = False
        for baud in bauds:
            port_cfg = PortConfig(
                id=f"scan_{port_index}", port=port, baud=baud,
                timeout_ms=120, retries=0,
            )
            candidate = SerialTransport(port_cfg, read_only=True)
            try:
                candidate.open()
            except Exception as exc:
                baud_errors.append(f"{baud} bps: {exc}")
                continue
            if progress and len(bauds) > 1:
                progress(f"{port}: 以 {baud} bps 探测…")
            found_here = 0
            try:
                found_here = _probe_port(
                    candidate, port, description, result, stopped, progress)
            finally:
                candidate.close()
            if found_here:
                found_any = True
                break
            if stopped():
                break
        if not found_any and not stopped():
            if baud_errors and len(baud_errors) == len(bauds):
                result.issues.append(f"{port}: " + "；".join(baud_errors))
            elif progress:
                progress(f"{port}: {len(bauds)} 个波特率均无响应")
