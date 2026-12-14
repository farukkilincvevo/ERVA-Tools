"""Security boundaries and localhost-only integration tests for ErvaServer."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import paramiko
import server_core as core


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def profile(self, **kwargs):
        p = {"name":"Test Server","host":"127.0.0.1","username":"demo","port":2222,"key_path":""}
        return {**p,**kwargs}

    def test_profile_input_valid(self):
        self.assertEqual(core.validate_profile(self.profile())["port"],2222)

    def test_host_injection_rejected(self):
        for host in ("127.0.0.1; rm -rf /","abc\nx","root@evil","evil/a","a..b",""):
            with self.subTest(host=host),self.assertRaises(core.ServerError):
                core.validate_profile(self.profile(host=host))

    def test_bad_username_port(self):
        for change in ({"username":"a; rm -rf /"},{"username":"-oProxyCommand=x"},
                       {"port":0},{"port":65536},{"port":"22;shutdown"}):
            with self.subTest(change=change),self.assertRaises(core.ServerError):
                core.validate_profile(self.profile(**change))

    def test_save_read_no_password(self):
        p=self.profile()
        core.save_profiles([p],self.home)
        read=core.load_profiles(self.home)
        self.assertEqual(read,[p])
        content=(self.home/"profiles.json").read_text()
        self.assertNotIn("password",content)
        self.assertNotIn("secret",content)

    def test_duplicate_profiles(self):
        with self.assertRaises(core.ServerError):
            core.save_profiles([self.profile(),self.profile(name="test server")],self.home)

    def test_trust_key_persists_and_changed_rejected(self):
        one=paramiko.RSAKey.generate(1024)
        two=paramiko.RSAKey.generate(1024)
        p=self.profile()
        observed={"entry":"[127.0.0.1]:2222","fingerprint":core.fingerprint(one),
                  "key":one,"algorithm":one.get_name()}
        self.assertTrue(core.trust_host(p,observed,self.home).startswith("SHA256:"))
        self.assertIn("[127.0.0.1]:2222",paramiko.HostKeys(str(core.known_hosts(self.home))))
        with self.assertRaises(core.ServerError):
            core.trust_host(p,{**observed,"key":two,"fingerprint":core.fingerprint(two)},self.home)

    def test_trust_mismatched_entry_rejected(self):
        key=paramiko.RSAKey.generate(1024)
        p=self.profile()
        with self.assertRaises(core.ServerError):
            core.trust_host(p,{"entry":"evil","fingerprint":core.fingerprint(key),"key":key},self.home)

    def test_known_hosts_link_rejected(self):
        link=self.home/"known_hosts"
        try:
            link.symlink_to(self.home/"other")
        except (OSError,NotImplementedError):
            self.skipTest("No symlink capability")
        with self.assertRaises(core.ServerError):
            core.known_hosts(self.home)

    def test_read_command_allowlist(self):
        fake=object()
        with patch("server_core.run_command",return_value={"stdout":"","stderr":"","exit_code":0}) as runner:
            core.read_status(fake,"docker")
            runner.assert_called_once_with(fake,core.READ_COMMANDS["docker"])
            with self.assertRaises(core.ServerError):
                core.read_status(fake,"rm -rf /")

    def test_docker_actions_safe(self):
        self.assertEqual(core.docker_command("restart","my-app_01"),"docker restart -- my-app_01")
        for name in ("evil;shutdown","$(whoami)","/etc/passwd","a b","-help",""):
            with self.subTest(name=name),self.assertRaises(core.ServerError):
                core.docker_command("stop",name)
        with self.assertRaises(core.ServerError):
            core.docker_command("delete","good")

    def test_overview_parsing(self):
        m=core.parse_overview("0.22 0.40 0.50 3/200 7\n7200.3 123\n"
                              "MemTotal: 8192000 kB\nMemAvailable: 4096000 kB\n")
        self.assertEqual(m["ram_used_percent"],50)
        self.assertEqual(m["uptime_hours"],2.0)

    def test_docker_json_lines(self):
        raw='{"Names":"media","Image":"nginx","State":"running","Status":"Up"}\n'
        self.assertEqual(core.parse_docker(raw)[0]["Names"],"media")
        with self.assertRaises(core.ServerError):
            core.parse_docker("not json")

    def test_client_reject_policy(self):
        with patch("server_core._paramiko") as factory:
            fake=Mock()
            factory.return_value.SSHClient.return_value=fake
            fake.connect.side_effect=OSError("unreachable")
            with self.assertRaises(OSError):
                core.connect(self.profile(),self.home)
            factory.return_value.RejectPolicy.assert_called_once()
            fake.set_missing_host_key_policy.assert_called_once()
            fake.close.assert_called_once()

    def test_bound_output_and_error_on_timeout(self):
        ch=Mock()
        ch.recv_ready.return_value=True
        ch.recv.return_value=b"x"*100
        ch.recv_stderr_ready.return_value=False
        ch.exit_status_ready.return_value=False
        fake=Mock()
        fake.get_transport.return_value.is_active.return_value=True
        fake.get_transport.return_value.open_session.return_value=ch
        with self.assertRaises(core.ServerError):
            core.run_command(fake,"echo test",timeout=.5,max_output=120)
        ch.close.assert_called()


if __name__=="__main__":
    unittest.main()
