"""Build a disposable MQ-7 firmware project. Upload only after local confirmation."""
import argparse
from getpass import getpass
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def literal(value):
    return '"' + ''.join(f'\\{byte:03o}' for byte in value.encode('utf-8')) + '"'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', help='Offer interactive provisioning on this serial port')
    parser.add_argument('--mq2', action='store_true', help='Use the MQ-2 diagnostic sensor on GPIO34')
    args = parser.parse_args()
    port = args.port
    if port:
        if not sys.stdin.isatty():
            parser.error('Run setup in an interactive terminal')
        local = ROOT / '.local'
        context = ssl.create_default_context(cafile=str(local / 'ca.pem'))
        context.load_cert_chain(local / 'device.pem', local / 'device.key')
        values = {name: (local / file).read_text(encoding='ascii').strip()
                  for name, file in [('ENDPOINT', 'endpoint'), ('CA', 'ca.pem'),
                                     ('CERT', 'device.pem'), ('KEY', 'device.key')]}
        print('Use a private 2.4 GHz test network. Stop any USB bridge or simulator first.')
        print('The board will retain the network password and AWS IoT device key in flash.')
        values['SSID'] = input('Wi-Fi name (Enter cancels): ')
        if not values['SSID']:
            return
        values['PASSWORD'] = getpass('Wi-Fi password (hidden): ')
        if not 1 <= len(values['SSID'].encode()) <= 32 or not 8 <= len(values['PASSWORD'].encode()) <= 63:
            parser.error('Expected a 1-32 byte SSID and an 8-63 byte WPA passphrase')
    else:
        values = dict.fromkeys(['SSID', 'PASSWORD', 'ENDPOINT', 'CA', 'CERT', 'KEY'], 'compile-only')
    with tempfile.TemporaryDirectory(prefix='angithi-') as temp:
        project = Path(temp)
        source = ROOT / 'firmware/mq7'
        shutil.copy(source / 'platformio.ini', project)
        shutil.copytree(source / 'src', project / 'src')
        (project / 'include').mkdir()
        header = '#pragma once\n#define NETWORK_ENABLED 1\n' + ''.join(
            f'static const char {name}[] = {literal(value)};\n' for name, value in values.items())
        if args.mq2:
            header += '#define USE_MQ2 1\n'
        (project / 'include/secrets.h').write_text(header, encoding='ascii')
        cmd = [sys.executable, '-m', 'platformio', 'run']
        print('Compiling cloud firmware...', flush=True)
        if subprocess.run(cmd, cwd=temp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            raise SystemExit('Build failed. Check PlatformIO with the serial-only project first.')
        if not port:
            print('Compile check passed with dummy credentials. No upload.')
            return
        print(f'Upload will replace the current sketch on {port} and start publishing GPIO34 to AWS.')
        if input('Confirm ESP32, protected GPIO34 wiring and upload by typing FLASH: ') != 'FLASH':
            return
        if subprocess.run(cmd + ['-t', 'upload', '--upload-port', port], cwd=temp,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            raise SystemExit('Upload failed. Check the selected port and board.')
        print('Upload completed. Check for MQTT connected and fresh hardware readings.')


if __name__ == '__main__':
    main()
