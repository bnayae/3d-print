from print3d.config import PrinterConfig, home, load_printer_config, redact


def test_env_overrides_file(tmp_path, monkeypatch):
    monkeypatch.setenv("PRINT3D_HOME", str(tmp_path))
    (tmp_path / "printer.env").write_text("AD5X_HOST=1.2.3.4\n")
    cfg = load_printer_config({"AD5X_HOST": "5.6.7.8", "PRINT3D_HOME": str(tmp_path)})
    assert cfg.host == "5.6.7.8"


def test_file_used_and_default_host(tmp_path):
    env = {"PRINT3D_HOME": str(tmp_path)}
    assert load_printer_config(env).host == "192.168.1.50"
    (tmp_path / "printer.env").write_text(
        '# c\nAD5X_HOST=1.2.3.4\nAD5X_SERIAL="S1"\nAD5X_CHECK_CODE=\'C1\'\n'
    )
    cfg = load_printer_config(env)
    assert (cfg.host, cfg.serial, cfg.check_code) == ("1.2.3.4", "S1", "C1")
    assert cfg.has_http


def test_has_http_false_without_creds(tmp_path):
    assert not load_printer_config({"PRINT3D_HOME": str(tmp_path)}).has_http


def test_home_override(tmp_path, monkeypatch):
    monkeypatch.setenv("PRINT3D_HOME", str(tmp_path))
    assert home() == tmp_path


def test_repr_hides_secrets():
    cfg = PrinterConfig("h", "SECRET", "SECRET2")
    assert "SECRET" not in repr(cfg)


def test_redact():
    cfg = PrinterConfig("h", "SER1", "CC2")
    assert redact("sn=SER1 cc=CC2", cfg) == "sn=*** cc=***"
