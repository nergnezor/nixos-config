{ pkgs, ... }:

{
  environment.packages = [ pkgs.vim ];
  environment.etcBackupExtension = ".bak";
  system.stateVersion = "24.05";
}
