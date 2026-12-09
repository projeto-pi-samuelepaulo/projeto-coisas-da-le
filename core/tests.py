from decimal import Decimal
from io import BytesIO
import tempfile

from django.test import TestCase
from django.test import override_settings
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.urls import reverse
from PIL import Image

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
            follow=True,
        )

        self.assertRedirects(response, reverse("core:home"))
        usuario = get_user_model().objects.get(username="cliente")
        self.assertTrue(usuario.check_password("UmaSenhaForte-2026"))
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertContains(response, "Bem-vinda, Cliente")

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
        self.assertContains(
            response,
            "Não foi possível concluir o cadastro.",
        )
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
            follow=True,
        )

        self.assertRedirects(response, reverse("core:home"))
        self.assertIn("_auth_user_id", self.client.session)
        self.assertContains(response, "Login realizado com sucesso.")

    def test_login_invalido_exibe_mensagem_de_erro(self):
        response = self.client.post(
            reverse("core:login"),
            {"username": "cliente", "password": "incorreta"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Não foi possível entrar.")

    def test_logout_encerra_sessao(self):
        usuario = get_user_model().objects.create_user(
            username="cliente",
            password="UmaSenhaForte-2026",
        )
        self.client.force_login(usuario)

        response = self.client.post(reverse("core:logout"), follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Você saiu da sua conta.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_nao_aceita_get(self):
        self.assertEqual(
            self.client.get(reverse("core:logout")).status_code,
            405,
        )


class AutorizacaoTests(TestCase):
    def setUp(self):
        self.cliente = get_user_model().objects.create_user(
            username="cliente",
            password="SenhaForte-2026",
        )
        self.funcionario_sem_permissoes = get_user_model().objects.create_user(
            username="funcionario",
            password="SenhaForte-2026",
            is_staff=True,
        )
        self.produto = Roupa.objects.create(
            nome="Blusa",
            tamanho="M",
            categoria="Blusas",
            preco="49.90",
            estoque=2,
        )

    def test_pagamento_e_confirmacao_exigem_autenticacao(self):
        response = self.client.get(reverse("core:pagamento"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("core:login"), response.url)

        response = self.client.get(reverse("core:pedido_confirmado"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("core:login"), response.url)

    def test_cliente_nao_acessa_admin_de_produtos(self):
        self.client.force_login(self.cliente)
        for rota, args in (
            ("admin:core_roupa_add", ()),
            ("admin:core_roupa_change", (self.produto.pk,)),
            ("admin:core_roupa_delete", (self.produto.pk,)),
        ):
            response = self.client.get(reverse(rota, args=args))
            self.assertEqual(response.status_code, 302)
            response = self.client.post(reverse(rota, args=args), {})
            self.assertEqual(response.status_code, 302)

    def test_funcionario_precisa_de_permissao_de_modelo_para_alterar_produtos(self):
        self.client.force_login(self.funcionario_sem_permissoes)

        for rota, args in (
            ("admin:core_roupa_add", ()),
            ("admin:core_roupa_change", (self.produto.pk,)),
            ("admin:core_roupa_delete", (self.produto.pk,)),
        ):
            response = self.client.get(reverse(rota, args=args))
            self.assertEqual(response.status_code, 403)
            response = self.client.post(reverse(rota, args=args), {})
            self.assertEqual(response.status_code, 403)

    def test_administrador_autorizado_pode_editar_e_excluir_produtos(self):
        administrador = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="SenhaForte-2026",
        )
        self.client.force_login(administrador)

        response = self.client.post(
            reverse("admin:core_roupa_change", args=[self.produto.pk]),
            {
                "nome": "Blusa Editada",
                "descricao": "",
                "tamanho": "G",
                "categoria": "Blusas",
                "preco": "59.90",
                "estoque": "3",
                "ativa": "on",
                "_save": "Salvar",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.nome, "Blusa Editada")

        response = self.client.post(
            reverse("admin:core_roupa_delete", args=[self.produto.pk]),
            {"post": "yes"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Roupa.objects.filter(pk=self.produto.pk).exists())

    def test_pedido_da_sessao_so_e_exibido_ao_usuario_associado(self):
        pedido_demo = {
            "nome": "Pedido de Teste",
            "telefone": "85999999999",
            "endereco": "Rua de Teste",
            "pagamento": "Pix",
            "total": "49.90",
        }
        self.client.force_login(self.funcionario_sem_permissoes)
        session = self.client.session
        session["ultimo_pedido"] = pedido_demo
        session["ultimo_pedido_usuario_id"] = self.cliente.pk
        session.save()

        response = self.client.get(
            reverse("core:pedido_confirmado"),
            follow=True,
        )

        self.assertRedirects(response, reverse("core:home"))
        self.assertNotContains(response, "Pedido de Teste")
        self.assertContains(response, "Você não tem permissão")

        session = self.client.session
        session["ultimo_pedido_usuario_id"] = self.funcionario_sem_permissoes.pk
        session.save()
        response = self.client.get(reverse("core:pedido_confirmado"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pedido de Teste")
