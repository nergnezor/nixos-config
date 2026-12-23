{ config, modulesPath, pkgs, rexPackage, ... }:
let
  rexPort = 7297;
in
{
  imports = [ (modulesPath + "/installer/scan/not-detected.nix") ];
  boot.loader.systemd-boot.enable = true;
  boot.loader.systemd-boot.configurationLimit = 8;
  boot.kernelParams = [ "module_blacklist=i915" ];
  boot.loader.efi.canTouchEfiVariables = true;
  boot.initrd.availableKernelModules = [
    "xhci_pci" "usb_storage" "uas" "sd_mod" "ahci" "nvme"
    "sdhci_pci" "sdhci_acpi" "mmc_block"
  ];
  fileSystems."/" = {
    device = "/dev/disk/by-label/panda-root";
    fsType = "ext4";
  };
  fileSystems."/boot" = {
    device = "/dev/disk/by-label/PANDA-EFI";
    fsType = "vfat";
    options = [ "umask=0077" ];
  };

  networking.hostName = "lattepanda";
  networking.networkmanager.enable = true;
  networking.networkmanager.dispatcherScripts = [
    {
      source = pkgs.writeShellScript "prefer-ethernet" ''
        export PATH=/run/current-system/sw/bin
        case "$1:$2" in
          enp0s20u4:up|enp0s20u4:down|enp0s20u4:dhcp4-change|wlan0:up) ;;
          *) exit 0 ;;
        esac

        if ip -4 route show default dev enp0s20u4 | grep -q '^default'; then
          nmcli device set wlan0 autoconnect no
          if nmcli -t -f DEVICE connection show --active | grep -qx wlan0; then
            nmcli --wait 0 device disconnect wlan0
          fi
        else
          nmcli device set wlan0 autoconnect yes
        fi
      '';
    }
  ];
  hardware.enableRedistributableFirmware = true;
  time.timeZone = "Europe/Stockholm";
  services.journald.settings.Journal.SystemMaxUse = "128M";
  nix.gc = {
    automatic = true;
    dates = "weekly";
    options = "--delete-older-than 14d";
  };
  zramSwap = {
    enable = true;
    memoryPercent = 50;
  };
  nix.settings = {
    experimental-features = [ "nix-command" "flakes" ];
    max-jobs = 1;
    cores = 2;
  };
  services.tailscale.enable = true;
  services.nginx = {
    enable = true;
    virtualHosts.lattepanda = {
      default = true;
      root = ./lattepanda-home;
      extraConfig = ''
        add_header Referrer-Policy no-referrer;
        add_header X-Content-Type-Options nosniff;
        add_header Content-Security-Policy "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'";
      '';
    };
  };
  services.cockpit = {
    enable = true;
    openFirewall = false;
    allowed-origins = [ "https://${config.networking.hostName}:${toString config.services.cockpit.port}" ];
    settings.WebService.LoginTo = false;
  };
  networking.firewall.interfaces.tailscale0.allowedTCPPorts = [
    80
    rexPort
    config.services.cockpit.port
  ];
  services.openssh = {
    enable = true;
    settings = {
      PasswordAuthentication = false;
      KbdInteractiveAuthentication = false;
      PermitRootLogin = "no";
    };
  };
  users.users.erik = {
    isNormalUser = true;
    uid = 1000;
    linger = true;
    extraGroups = [ "wheel" "media" "networkmanager" ];
    openssh.authorizedKeys.keys = [
      "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOYvTkSE04r0vmgzpjdsDCfATF63c8ucQASQbl6/xjae erik.rosengren@uxstream.com"
    ];
  };

  users.groups.media = { };

  environment.systemPackages = with pkgs; [
    cifs-utils
    codex
    git
    ripgrep
    rexPackage
  ];
  systemd.user.services.rex = {
    wantedBy = [ "default.target" ];
    unitConfig.ConditionUser = "erik";
    serviceConfig = {
      ExecStart = "${rexPackage}/bin/rex server run --extra-listen tailnet://:${toString rexPort}";
      Restart = "on-failure";
      RestartSec = 10;
    };
  };
  fileSystems."/srv/media" = {
    device = "//192.168.1.16/media";
    fsType = "cifs";
    options = [
      "guest" "vers=3.1.1"
      "gid=media" "forcegid" "file_mode=0660" "dir_mode=0770"
      "_netdev" "nofail" "x-systemd.automount" "x-systemd.mount-timeout=30s"
      "nosuid" "nodev" "noexec"
    ];
  };
  system.stateVersion = "26.11";
}
