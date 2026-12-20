{ pkgs, ... }:
let
  rexia = pkgs.stdenvNoCC.mkDerivation rec {
    pname = "rexia";
    version = "0.4.0";
    src = pkgs.fetchurl {
      url = "https://github.com/hackrdotsh/rexia/releases/download/v${version}/rexia_${version}-1_amd64.deb";
      hash = "sha256-B9YXVV6f+m97MxgXnFPCE92iIHtzmeOjKUgByhwlE38=";
    };

    nativeBuildInputs = with pkgs; [ dpkg autoPatchelfHook ];
    buildInputs = with pkgs; [ stdenv.cc.cc.lib libxcb libxkbcommon ];
    runtimeDependencies = with pkgs; [ fontconfig freetype wayland vulkan-loader libGL ];
    dontUnpack = true;
    installPhase = ''
      dpkg-deb -x "$src" unpacked
      mv unpacked/usr "$out"
      # Nix manages updates, so omit the Debian package installer and its policy.
      rm "$out/libexec/rexia-install-update" \
         "$out/share/polkit-1/actions/dev.hackr.rexia.install-update.policy" \
         "$out/share/rexia/package-format"
      mv "$out/libexec/rexia-bind-port" "$out/share/rexia/"
    '';
    meta.platforms = [ "x86_64-linux" ];
  };
in
{
  environment.systemPackages = [ rexia ];
  environment.pathsToLink = [ "/share/rexia" ];

  # The release binary checks both absolute paths before it calls pkexec.
  systemd.tmpfiles.rules = [
    "L /usr/libexec/rexia-bind-port - - - - /run/current-system/sw/share/rexia/rexia-bind-port"
    "L /usr/share/polkit-1/actions/dev.hackr.rexia.bind-port.policy - - - - /run/current-system/sw/share/polkit-1/actions/dev.hackr.rexia.bind-port.policy"
  ];
}
