"""Dados da página verde (pagina-online/escala.html) quando ela roda neste sistema.

A página guarda tudo em documentos JSON, como fazia no claude.ai:
  cfap/alunos, cfap/impedimentos, cfap/config, cfap/brasoes  e  escalas/<AAAA-MM-DD>.
Cada gravação ganha um número de versão crescente; assim cada tela aberta busca só o que mudou."""

from django.conf import settings
from django.db import models


class DocPagina(models.Model):
    col = models.CharField("coleção", max_length=40)
    ident = models.CharField("documento", max_length=80)
    dados = models.JSONField("dados", null=True, blank=True)
    apagado = models.BooleanField(default=False)
    versao = models.BigIntegerField(db_index=True, default=0)
    atualizado = models.DateTimeField(auto_now=True)
    por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "dado da página"
        verbose_name_plural = "dados da página"
        constraints = [models.UniqueConstraint(fields=["col", "ident"], name="doc_pagina_unico")]

    def __str__(self):
        return f"{self.col}/{self.ident}"


class TravaPagina(models.Model):
    """Evita que duas telas abertas gerem a mesma escala automática ao mesmo tempo."""
    chave = models.CharField(max_length=120, unique=True)
    ate = models.DateTimeField()


class PublicoPagina(models.Model):
    """Versão pública (link sem login), atualizada ao tocar “Marcar como publicada”."""
    html = models.TextField()
    atualizado = models.DateTimeField(auto_now=True)


class ChaveXerifes(models.Model):
    """Chave do app Xerifes (teste) que fica no GitHub (outro endereço) para mandar alterações para cá."""
    chave = models.CharField(max_length=80, unique=True)
    criada = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "chave do app Xerifes (teste)"
        verbose_name_plural = "chaves do app Xerifes (teste)"
