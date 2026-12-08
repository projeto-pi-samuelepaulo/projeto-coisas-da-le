from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import CadastroForm, RoupaForm
from .models import ItemPedido, Pedido, Roupa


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


class RoupaFormTests(TestCase):
    def test_campos_validam_preco_tamanho_categoria_e_estoque(self):
        form = RoupaForm(data={
            "nome": "Produto inválido",
            "descricao": "",
            "tamanho": " ",
            "categoria": " ",
            "preco": "0",
            "estoque": "-1",
            "ativa": "on",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("tamanho", form.errors)
        self.assertIn("categoria", form.errors)
        self.assertIn("preco", form.errors)
        self.assertIn("estoque", form.errors)


class AdminCrudRoupaTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="adminprodutos",
            email="adminprodutos@example.com",
            password="SenhaForte-2026",
        )
        self.client.force_login(self.admin)

    def dados_produto(self):
        return {
            "nome": "Vestido Azul",
            "descricao": "Vestido para o dia a dia",
            "tamanho": "M",
            "categoria": "Vestidos",
            "preco": "120.00",
            "estoque": "5",
            "ativa": "on",
        }

    def imagem_teste(self):
        conteudo = BytesIO()
        Image.new("RGB", (1, 1), color="red").save(conteudo, format="PNG")
        return SimpleUploadedFile(
            "vestido.png",
            conteudo.getvalue(),
            content_type="image/png",
        )

    def test_admin_cadastra_visualiza_edita_e_exclui_produto_com_imagem(self):
        with TemporaryDirectory() as media_dir:
            with override_settings(MEDIA_ROOT=media_dir):
                dados = self.dados_produto()
                dados["imagem"] = self.imagem_teste()
                response = self.client.post(
                    reverse("core:produto_criar"),
                    dados,
                )
                produto = Roupa.objects.get(nome="Vestido Azul")

                self.assertRedirects(
                    response,
                    reverse(
                        "core:produto_detalhe_admin",
                        args=[produto.pk],
                    ),
                )
                self.assertTrue(produto.imagem.storage.exists(produto.imagem.name))

                response = self.client.get(
                    reverse(
                        "core:produto_detalhe_admin",
                        args=[produto.pk],
                    )
                )
                self.assertContains(response, "Vestido Azul")

                dados = self.dados_produto()
                dados["nome"] = "Vestido Atualizado"
                dados["preco"] = "135.50"
                response = self.client.post(
                    reverse("core:produto_editar", args=[produto.pk]),
                    dados,
                )
                self.assertRedirects(
                    response,
                    reverse(
                        "core:produto_detalhe_admin",
                        args=[produto.pk],
                    ),
                )
                produto.refresh_from_db()
                self.assertEqual(produto.nome, "Vestido Atualizado")
                self.assertEqual(str(produto.preco), "135.50")
                self.assertTrue(produto.imagem)

                delete_url = reverse("core:produto_excluir", args=[produto.pk])
                self.assertEqual(self.client.get(delete_url).status_code, 200)
                self.assertTrue(Roupa.objects.filter(pk=produto.pk).exists())
                response = self.client.post(delete_url)
                self.assertRedirects(response, reverse("core:produtos_admin"))
                self.assertFalse(Roupa.objects.filter(pk=produto.pk).exists())

    def test_cliente_nao_autenticado_ou_sem_permissao_nao_gerencia_produtos(self):
        url = reverse("core:produto_criar")
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

        cliente = get_user_model().objects.create_user(
            username="cliente",
            password="SenhaForte-2026",
        )
        self.client.force_login(cliente)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_get_nao_exclui_produto(self):
        produto = Roupa.objects.create(
            nome="Blusa",
            tamanho="P",
            categoria="Blusas",
            preco="35.00",
            estoque=1,
        )

        response = self.client.get(
            reverse("core:produto_excluir", args=[produto.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Roupa.objects.filter(pk=produto.pk).exists())

    def test_produto_referenciado_por_pedido_nao_e_excluido(self):
        produto = Roupa.objects.create(
            nome="Calça",
            tamanho="M",
            categoria="Calças",
            preco="80.00",
            estoque=1,
        )
        cliente = get_user_model().objects.create_user(username="comprador")
        pedido = Pedido.objects.create(
            cliente=cliente,
            nome_entrega="Comprador",
            telefone="85999999999",
            endereco_entrega="Rua de teste",
        )
        ItemPedido.objects.create(
            pedido=pedido,
            roupa=produto,
            quantidade=1,
            preco_unitario=produto.preco,
        )

        response = self.client.post(
            reverse("core:produto_excluir", args=[produto.pk])
        )

        self.assertRedirects(
            response,
            reverse("core:produto_detalhe_admin", args=[produto.pk]),
        )
        self.assertTrue(Roupa.objects.filter(pk=produto.pk).exists())
