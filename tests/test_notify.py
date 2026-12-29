from unittest import mock

from pulsecheck import cli, config, notify
from pulsecheck.checks import Result

IMG = "nickfedor/shoutrrr:x"


def test_command_modes():
    assert notify.command("docker", IMG) == ["docker", "run", "--rm", IMG]
    assert notify.command("/opt/sh", IMG) == ["/opt/sh"]
    with mock.patch.object(notify, "_docker_ok", return_value=True):
        assert notify.command("auto", IMG)[0] == "docker"
    with mock.patch.object(notify, "_docker_ok", return_value=False):
        assert notify.command("auto", IMG) == ["shoutrrr"]


def test_is_available():
    assert not notify.is_available([])
    with mock.patch.object(notify, "_docker_ok", return_value=True):
        assert notify.is_available(["docker", "run", "--rm", IMG])
    with mock.patch.object(notify, "_docker_ok", return_value=False):
        assert not notify.is_available(["docker", "run", "--rm", IMG])
    with mock.patch.object(notify.shutil, "which", return_value="/usr/local/bin/shoutrrr"):
        assert notify.is_available(["shoutrrr"])
    with mock.patch.object(notify.shutil, "which", return_value=None):
        assert not notify.is_available(["shoutrrr"])


def test_run_falls_back_to_httpnotify_when_shoutrrr_missing(tmp_path):
    cfg = config.from_dict(
        {
            "state_file": str(tmp_path / "pulsecheck.db"),
            "notify": {"urls": ["discord://tok@123"]},
            "sites": [{"name": "a", "url": "http://a", "down_after": 1}],
        }
    )
    posted = []

    async def fake_post(url, headers, body):
        posted.append((url, body))
        return 204

    with (
        mock.patch.object(notify, "is_available", return_value=False),
        mock.patch.object(cli, "run_check", return_value=Result(False, 5, error="boom")),
        mock.patch.object(cli, "post", side_effect=fake_post),
        mock.patch.object(notify, "send") as mock_send,
    ):
        assert cli.run(cfg, fail_on_down=True, force=True) == 1
        mock_send.assert_not_called()
    assert len(posted) == 1 and posted[0][0] == "https://discord.com/api/webhooks/123/tok"


def test_test_notify_uses_http_fallback_when_shoutrrr_missing(capsys):
    cfg = config.from_dict(
        {
            "notify": {"urls": ["discord://tok@123", "smtp://u:p@h/?to=a"]},
            "sites": [{"name": "a", "url": "http://a"}],
        }
    )
    with (
        mock.patch.object(notify, "is_available", return_value=False),
        mock.patch.object(cli, "http_post", return_value=204) as mock_post,
    ):
        assert cli.test_notify(cfg) == 1  # smtp unsupported in fallback
    assert mock_post.call_count == 1
    captured = capsys.readouterr()
    out = captured.out + captured.err
    assert "http fallback" in out.lower()


def test_send_survives_missing_binary(capsys):
    notify.send(["/nonexistent/shoutrrr"], ["logger://"], "hi")
    assert "notify failed" in capsys.readouterr().err
