"""
Módulo para carregar e gerenciar configurações da aplicação.

Ordem de prioridade (maior → menor):
  1. Variáveis de ambiente / .env  (ex: LAYOUT__HEADER_LOGO_WIDTH=160)
  2. config.json

Mapeamento ENV → JSON:
  Separador de seção: __ (duplo underscore)
  Ex: LDAP__SERVER        → config["ldap"]["server"]
      COLORS__PRIMARY_BLUE → config["colors"]["primary_blue"]
      APP__TITLE           → config["app"]["title"]

Ao iniciar, o loader:
  - Carrega config.json
  - Carrega .env (via python-dotenv)
  - Sobrescreve valores do JSON com os do .env quando existirem
  - Expõe save_env() para persistir uma chave de volta ao .env
  - Expõe save_json() para persistir uma chave de volta ao config.json
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

try:
    from dotenv import load_dotenv, set_key, dotenv_values
    _DOTENV_AVAILABLE = True
except ImportError:
    _DOTENV_AVAILABLE = False


class ConfigLoader:
    """Carregador de configurações com sincronismo .env ↔ config.json"""

    _instance = None

    # ── Singleton ────────────────────────────────────────────────────────────

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        
        # --- CORREÇÃO DO CAMINHO PARA PYINSTALLER ---
        if getattr(sys, 'frozen', False):
            # Se estiver rodando como executável (.exe), usa a pasta onde o .exe está
            self._base_dir = Path(sys.executable).parent
        else:
            # Se estiver rodando como script normal (.py), usa a pasta do script
            self._base_dir = Path(__file__).parent
            
        self._json_path = self._base_dir / "config.json"
        self._env_path  = self._base_dir / ".env"
        self._config: Dict[str, Any] = {}
        self._load()

    # ── Carregamento ─────────────────────────────────────────────────────────

    def _load(self):
        """Carrega JSON, depois sobrescreve com valores do .env."""
        self._config = self._load_json()
        self._apply_env()

    def _load_json(self) -> Dict[str, Any]:
        if not self._json_path.exists():
            raise FileNotFoundError(f"config.json não encontrado em: {self._json_path}")
        with open(self._json_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _apply_env(self):
        """Lê o .env e sobrescreve as chaves correspondentes no config."""
        if not _DOTENV_AVAILABLE:
            return
        # override=True garante que o .env sempre prevalece sobre o ambiente do SO
        load_dotenv(self._env_path, override=True)

        env_values = dotenv_values(self._env_path) if self._env_path.exists() else {}

        for env_key, env_val in env_values.items():
            parts = env_key.lower().split("__")
            if len(parts) < 2:
                continue  # variáveis sem __ não mapeiam para o JSON hierárquico
            self._set_nested(self._config, parts, self._cast(env_val))

    # ── Helpers internos ─────────────────────────────────────────────────────

    @staticmethod
    def _cast(value: str) -> Any:
        """Converte string do .env para o tipo Python mais adequado."""
        if value.lower() in ("true", "yes"):
            return True
        if value.lower() in ("false", "no"):
            return False
        try:
            return int(value)
        except ValueError:
            pass
        try:
            return float(value)
        except ValueError:
            pass
        return value

    @staticmethod
    def _set_nested(d: dict, keys: list, value: Any):
        """Atribui d[keys[0]][keys[1]]... = value, criando dicts se necessário."""
        for k in keys[:-1]:
            d = d.setdefault(k, {})
        d[keys[-1]] = value

    @staticmethod
    def _get_nested(d: dict, keys: list) -> Any:
        for k in keys:
            if not isinstance(d, dict):
                raise KeyError(k)
            d = d[k]
        return d

    @staticmethod
    def _json_key_to_env(key: str) -> str:
        """'layout.header_logo_width' → 'LAYOUT__HEADER_LOGO_WIDTH'"""
        return key.replace(".", "__").upper()

    # ── API pública ───────────────────────────────────────────────────────────

    def get(self, key: str, default: Any = None) -> Any:
        """
        Retorna o valor da chave (notação de ponto).
        Ex: config.get('layout.header_logo_width', 140)
        """
        try:
            return self._get_nested(self._config, key.split("."))
        except (KeyError, TypeError):
            return default

    def set(self, key: str, value: Any,
            persist_env: bool = True, persist_json: bool = True):
        """
        Altera um valor em memória e opcionalmente persiste no .env e/ou config.json.

        Ex:
            config.set('layout.header_logo_width', 160)
            config.set('ldap.server', '10.1.100.5', persist_json=False)
        """
        parts = key.split(".")
        self._set_nested(self._config, parts, value)

        if persist_env:
            self.save_env(key, value)
        if persist_json:
            self.save_json()

    def get_section(self, section: str) -> Dict[str, Any]:
        """Retorna uma seção completa."""
        return self._config.get(section, {})

    def get_all(self) -> Dict[str, Any]:
        return self._config

    def reload(self):
        """Relê o .env e o config.json do disco."""
        self._initialized = False
        self._config = {}
        self._initialized = True
        self._load()

    # ── Persistência ─────────────────────────────────────────────────────────

    def save_env(self, key: str, value: Any):
        """
        Persiste uma chave no .env.
        Ex: config.save_env('layout.header_logo_width', 160)
            → LAYOUT__HEADER_LOGO_WIDTH=160 no .env
        """
        if not _DOTENV_AVAILABLE:
            return
        env_key = self._json_key_to_env(key)
        # Garante que o arquivo existe
        self._env_path.touch(exist_ok=True)
        set_key(str(self._env_path), env_key, str(value))

    def save_json(self):
        """Persiste o estado atual do config em memória no config.json."""
        with open(self._json_path, "w", encoding="utf-8") as f:
            json.dump(self._config, f, indent=2, ensure_ascii=False)


# Instância global
config = ConfigLoader()