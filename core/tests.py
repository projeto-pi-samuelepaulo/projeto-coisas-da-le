from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse

from .forms import CadastroForm
from .models import Roupa


class CadastroFormTests(TestCase):
    def test_campos_obrigatorios_sao_validados(self):
        form = CadastroForm(
            data={
                "username": "",
                "first_name": "",
                "email": "",
                "password1": "",
                "password2": "",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)
        self.assertIn("first_name", form.errors)
        self.assertIn("email", form.errors)
        self.assertIn("password1", form.errors)
        self.assertIn("password2", form.errors)


class ContaClienteTests(TestCase):
    def test_paginas_de_login_e_cadastro_exibem_formularios(self):
        login_response = self.client.get(reverse("core:login"))
        cadastro_response = self.client.get(reverse("core:cadastro"))

        self.assertEqual(login_response.status_code, 200)
        self.assertContains(login_response, "Boas-vindas de volta")
        self.assertContains(login_response, 'name="username"')
        self.assertEqual(cadastro_response.status_code, 200)
        self.assertContains(cadastro_response, "Crie sua conta")
        self.assertContains(cadastro_response, 'name="email"')

    def test_cadastro_cria_cliente_autenticado(self):
        response = self.client.post(
            reverse("core:cadastro"),
            {
                "username": "cliente",
                "first_name": "Cliente",
                "email": "cliente@example.com",
                "password1": "UmaSenhaForte-2026",
                "password2": "UmaSenhaForte-2026",
            },
        )

        self.assertRedirects(response, reverse("core:home"))
        usuario = get_user_model().objects.get(username="cliente")
        self.assertTrue(usuario.check_password("UmaSenhaForte-2026"))
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertIn("_auth_user_id", self.client.session)

    def test_cadastro_invalido_exibe_erros(self):
        response = self.client.post(
            reverse("core:cadastro"),
            {
                "username": "",
                "first_name": "",
                "email": "",
                "password1": "",
                "password2": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Este campo é obrigatório.")
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_login_com_credenciais_validas(self):
        get_user_model().objects.create_user(
            username="cliente",
            password="UmaSenhaForte-2026",
        )

        response = self.client.post(
            reverse("core:login"),
            {
                "username": "cliente",
                "password": "UmaSenhaForte-2026",
            },
        )

        self.assertRedirects(response, reverse("core:home"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_logout_encerra_sessao(self):
        usuario = get_user_model().objects.create_user(
            username="cliente",
            password="UmaSenhaForte-2026",
        )
        self.client.force_login(usuario)

        response = self.client.post(reverse("core:logout"))

        self.assertRedirects(response, reverse("core:home"))
        self.assertNotIn("_auth_user_id", self.client.session)


class CatalogoTests(TestCase):
    def criar_roupa(self, **kwargs):
        dados = {
            "nome": "Blusa de teste",
            "descricao": "Uma peça cadastrada no banco.",
            "tamanho": "M",
            "categoria": "Blusas",
            "preco": "89.90",
            "estoque": 5,
            "ativa": True,
        }
        dados.update(kwargs)
        return Roupa.objects.create(**dados)

    def test_paginas_listam_apenas_produtos_ativos_do_banco(self):
        ativa = self.criar_roupa()
        inativa = self.criar_roupa(
            nome="Peça inativa",
            categoria="Vestidos",
            ativa=False,
        )

        for nome, url in (
            ("core:home", reverse("core:home")),
            ("core:colecoes", reverse("core:colecoes")),
            ("core:novidades", reverse("core:novidades")),
        ):
            with self.subTest(pagina=nome):
                response = self.client.get(url)
                self.assertContains(response, ativa.nome)
                self.assertNotContains(response, inativa.nome)

    def test_colecoes_filtram_produtos_por_categoria(self):
        blusa = self.criar_roupa()
        vestido = self.criar_roupa(
            nome="Vestido de teste",
            categoria="Vestidos",
        )

        response = self.client.get(
            reverse("core:colecoes"),
            {"categoria": "Vestidos"},
        )

        self.assertContains(response, vestido.nome)
        self.assertNotContains(response, blusa.nome)

    def test_detalhe_exibe_produto_ativo_e_rejeita_inativo(self):
        ativa = self.criar_roupa()
        inativa = self.criar_roupa(nome="Peça inativa", ativa=False)

        response = self.client.get(
            reverse("core:produto", args=[ativa.pk])
        )
        self.assertContains(response, ativa.nome)

        response = self.client.get(
            reverse("core:produto", args=[inativa.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_administrador_pode_criar_editar_e_excluir_produto(self):
        administrador = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="UmaSenhaForte-2026",
        )
        self.client.force_login(administrador)

        dados = {
            "nome": "Produto administrativo",
            "descricao": "Descrição do produto",
            "tamanho": "M",
            "categoria": "Blusas",
            "preco": "99.90",
            "estoque": "3",
            "ativa": "on",
        }
        response = self.client.post(
            reverse("admin:core_roupa_add"),
            dados,
        )
        self.assertEqual(response.status_code, 302)
        roupa = Roupa.objects.get(nome="Produto administrativo")

        dados["nome"] = "Produto editado"
        response = self.client.post(
            reverse("admin:core_roupa_change", args=[roupa.pk]),
            dados,
        )
        self.assertEqual(response.status_code, 302)
        roupa.refresh_from_db()
        self.assertEqual(roupa.nome, "Produto editado")

        response = self.client.post(
            reverse("admin:core_roupa_delete", args=[roupa.pk]),
            {"post": "yes"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Roupa.objects.filter(pk=roupa.pk).exists())
