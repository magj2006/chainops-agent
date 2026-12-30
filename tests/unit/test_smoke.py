from chainops_agent import main


def test_main(capsys):
    main()

    captured = capsys.readouterr()

    assert "Hello from chainops-agent!" in captured.out
