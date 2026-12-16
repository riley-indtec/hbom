{
  description = "hbom flake";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
    pyproject-nix = {
      url = "github:nix-community/pyproject.nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = { self, nixpkgs, pyproject-nix, ... }:
  let
    supportedSystems = [
      "aarch64-darwin"
      "aarch64-linux"
      "x86_64-darwin"
      "x86_64-linux"
    ];
    forAllSystems = nixpkgs.lib.genAttrs supportedSystems;
    pkgsFor = forAllSystems (system: import nixpkgs { inherit system; });
    project = pyproject-nix.lib.project.loadPyproject {
      projectRoot = ./.;
    };
  in {
    devShells = forAllSystems (system:
    let
      pkgs = pkgsFor.${system};
      python = pkgs.python3;
    in {
      default = 
      let
        arg = project.renderers.withPackages { inherit python; };
        pythonEnv = python.withPackages arg;
      in pkgs.mkShell {
        packages = with pkgs; [
          pythonEnv
          typst
        ];

        shellHook = ''
          echo "Using hbom devShell!"
          python3 --version
          echo ""
        '';
      };
    });

    packages = forAllSystems (system:
    let
      pkgs = pkgsFor.${system};
      python = pkgs.python3;
    in rec {
      hbom =
      let
        attrs = project.renderers.buildPythonPackage{ inherit python; };
      in python.pkgs.buildPythonPackage (attrs);

      default = hbom;
    });
  };
}
