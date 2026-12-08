from datetime import timedelta

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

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
    def setUp(self):
        self.roupa = Roupa.objects.create(
            nome="Blusa Azul",
            descricao="Blusa confortável",
            tamanho="M",
            categoria="Blusas",
            preco="49.90",
            estoque=4,
        )
        self.roupa_inativa = Roupa.objects.create(
            nome="Blusa Inativa",
            tamanho="P",
            categoria="Inativas",
            preco="25.00",
            estoque=2,
            ativa=False,
        )
        Roupa.objects.create(
            nome="Calça Verde",
            tamanho="G",
            categoria="Calças",
            preco="75.00",
            estoque=3,
        )

    def test_paginas_de_catalogo_exibem_produtos_ativos_do_banco(self):
        for nome_rota in ("home", "colecoes", "novidades"):
            response = self.client.get(reverse(f"core:{nome_rota}"))

            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Blusa Azul")
            self.assertNotContains(response, "Blusa Inativa")

    def test_filtro_por_categoria_consulta_o_banco(self):
        response = self.client.get(
            reverse("core:colecoes"),
            {"categoria": "Blusas"},
        )

        self.assertContains(response, "Blusa Azul")
        self.assertNotContains(response, "Calça Verde")
        self.assertNotContains(response, "Blusa Inativa")
        self.assertNotContains(response, "Inativas")

    def test_novidades_priorizam_produtos_cadastrados_mais_recentemente(self):
        Roupa.objects.filter(pk=self.roupa.pk).update(
            criada_em=timezone.now() - timedelta(days=1)
        )

        response = self.client.get(reverse("core:novidades"))
        conteudo = response.content.decode()

        self.assertLess(
            conteudo.index("Calça Verde"),
            conteudo.index("Blusa Azul"),
        )

    def test_detalhe_exibe_produto_ativo_e_retorna_404_para_inativo(self):
        response = self.client.get(
            reverse("core:produto", args=[self.roupa.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Blusa Azul")
        self.assertContains(response, "49,90")

        response = self.client.get(
            reverse("core:produto", args=[self.roupa_inativa.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_produto_do_banco_pode_ser_adicionado_e_exibido_no_carrinho(self):
        self.client.post(
            reverse("core:adicionar_carrinho", args=[self.roupa.pk])
        )

        response = self.client.get(reverse("core:carrinho"))

        self.assertContains(response, "Blusa Azul")
        self.assertContains(response, "49,90")

    def test_produto_inativo_nao_pode_ser_adicionado_ao_carrinho(self):
        response = self.client.post(
            reverse("core:adicionar_carrinho", args=[self.roupa_inativa.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotIn("carrinho", self.client.session)

    def test_checkout_bloqueia_produto_desativado_que_ja_estava_no_carrinho(self):
        self.client.post(
            reverse("core:adicionar_carrinho", args=[self.roupa.pk])
        )
        self.roupa.ativa = False
        self.roupa.save()

        response = self.client.get(reverse("core:pagamento"))

        self.assertRedirects(response, reverse("core:carrinho"))


class AdministracaoProdutosTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="administrador",
            email="admin@example.com",
            password="SenhaForte-2026",
        )
        self.client.force_login(self.admin)

    def test_cliente_sem_permissao_nao_acessa_admin_de_produtos(self):
        cliente = get_user_model().objects.create_user(
            username="cliente",
            password="SenhaForte-2026",
        )
        self.client.force_login(cliente)

        response = self.client.get(reverse("admin:core_roupa_add"))

        self.assertEqual(response.status_code, 302)

    def test_administrador_cadastra_visualiza_edita_e_exclui_produto(self):
        add_url = reverse("admin:core_roupa_add")
        dados_produto = {
            "nome": "Vestido Azul",
            "descricao": "Vestido para o dia a dia",
            "tamanho": "M",
            "categoria": "Vestidos",
            "preco": "120.00",
            "estoque": "5",
            "ativa": "on",
        }

        response = self.client.post(add_url, dados_produto)
        self.assertEqual(response.status_code, 302)
        produto = Roupa.objects.get(nome="Vestido Azul")

        listagem = self.client.get(reverse("admin:core_roupa_changelist"))
        self.assertContains(listagem, "Vestido Azul")

        dados_produto["nome"] = "Vestido Atualizado"
        response = self.client.post(
            reverse("admin:core_roupa_change", args=[produto.pk]),
            dados_produto,
        )
        self.assertEqual(response.status_code, 302)
        produto.refresh_from_db()
        self.assertEqual(produto.nome, "Vestido Atualizado")

        response = self.client.post(
            reverse("admin:core_roupa_delete", args=[produto.pk]),
            {"post": "yes"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Roupa.objects.filter(pk=produto.pk).exists())
