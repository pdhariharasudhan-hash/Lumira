def rejecting_authority(monkeypatch, module_name):
    monkeypatch.setattr(
        f"{module_name}.run_through_main_brain",
        lambda *args, **kwargs: {
            "authorized": False,
            "brain": {"state": {"current_stage": "verification"}, "error": "rejected"},
        },
    )


def test_terminal_rejection_prevents_terminal_service(monkeypatch):
    import app.routes.project_terminal as route

    rejecting_authority(monkeypatch, "app.routes.project_terminal")

    class UnexpectedTerminal:
        def run(self, *args, **kwargs):
            raise AssertionError("terminal executed after Brain rejection")

    monkeypatch.setattr(route, "service", UnexpectedTerminal())
    result = route.terminal_run(
        "demo",
        "v1",
        route.TerminalRequest(
            project="demo",
            version="v1",
            command_id="pytest",
        ),
    )

    assert result["success"] is False
    assert result["code"] == "brain_validation_failed"
    assert result["final_status"] == "rejected"


def test_plugin_rejection_prevents_plugin_service(monkeypatch):
    import app.routes.plugins as route
    from fastapi import HTTPException

    rejecting_authority(monkeypatch, "app.routes.plugins")

    class Request:
        state = None

    try:
        route.execute_plugin(
            "demo-plugin",
            route.PluginExecutionRequest(input_data={"text": "hello"}),
            Request(),
        )
    except HTTPException as exc:
        assert exc.status_code == 409
        assert exc.detail["code"] == "brain_validation_failed"
    else:
        raise AssertionError("plugin route did not reject")


def test_image_rejection_prevents_provider(monkeypatch):
    import app.routes.image_generation as route
    from fastapi import HTTPException

    rejecting_authority(monkeypatch, "app.routes.image_generation")

    try:
        route.generate_image(route.ImageGenerationRequest(prompt="draw a diagram"))
    except HTTPException as exc:
        assert exc.status_code == 409
        assert exc.detail["code"] == "brain_validation_failed"
    else:
        raise AssertionError("image route did not reject")


def test_device_rejection_prevents_transport(monkeypatch):
    import app.routes.devices as route
    from fastapi import HTTPException

    rejecting_authority(monkeypatch, "app.routes.devices")

    try:
        route.send_device_command(
            "robot-1",
            route.DeviceCommandRequest(
                device_type="robot",
                action="robot.motion",
                payload={"motion": "stop"},
            ),
        )
    except HTTPException as exc:
        assert exc.status_code == 409
        assert exc.detail["code"] == "brain_validation_failed"
    else:
        raise AssertionError("device route did not reject")
