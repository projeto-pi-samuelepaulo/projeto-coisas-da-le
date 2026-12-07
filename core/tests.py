from io import BytesIO
import tempfile

from django.test import TestCase
from django.test import override_settings
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.urls import reverse
from PIL import Image

from .forms import CadastroForm, RoupaForm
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


class RoupaFormTests(TestCase):
    def test_formulario_valida_preco_tamanho_categoria_e_estoque(self):
        form = RoupaForm(
            data={
                "nome": "Blusa",
                "descricao": "",
                "tamanho": "   ",
                "categoria": " ",
                "preco": "0",
                "estoque": "-1",
                "ativa": "on",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("tamanho", form.errors)
        self.assertIn("categoria", form.errors)
        self.assertIn("preco", form.errors)
        self.assertIn("estoque", form.errors)


class ProdutoAdminViewsTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(
            username="gerente",
            password="UmaSenhaForte-2026",
            is_staff=True,
        )
        permissoes = Permission.objects.filter(
            content_type__app_label="core",
            codename__in=(
                "view_roupa",
                "add_roupa",
                "change_roupa",
                "delete_roupa",
            ),
        )
        self.admin.user_permissions.add(*permissoes)
        self.client.force_login(self.admin)

    def dados_produto(self, **alteracoes):
        dados = {
            "nome": "Blusa CRUD",
            "descricao": "Descrição da peça",
            "tamanho": "M",
            "categoria": "Blusas",
            "preco": "89.90",
            "estoque": "5",
            "ativa": "on",
        }
        dados.update(alteracoes)
        return dados

    def test_usuario_sem_permissao_nao_acessa_gerenciamento(self):
        cliente = get_user_model().objects.create_user(
            username="cliente",
            password="UmaSenhaForte-2026",
        )
        self.client.force_login(cliente)

        response = self.client.get(reverse("core:produtos_admin"))

        self.assertEqual(response.status_code, 403)

        gerente_sem_permissao = get_user_model().objects.create_user(
            username="sem-permissao",
            password="UmaSenhaForte-2026",
            is_staff=True,
        )
        self.client.force_login(gerente_sem_permissao)
        response = self.client.get(reverse("core:produto_criar"))
        self.assertEqual(response.status_code, 403)

    def test_cadastra_edita_e_exclui_produto_somente_por_post(self):
        response = self.client.post(
            reverse("core:produto_criar"),
            self.dados_produto(),
        )
        self.assertRedirects(response, reverse("core:produtos_admin"))
        roupa = Roupa.objects.get(nome="Blusa CRUD")

        response = self.client.post(
            reverse("core:produto_editar", args=[roupa.pk]),
            self.dados_produto(nome="Blusa atualizada"),
        )
        self.assertRedirects(response, reverse("core:produtos_admin"))
        roupa.refresh_from_db()
        self.assertEqual(roupa.nome, "Blusa atualizada")

        url_exclusao = reverse("core:produto_excluir", args=[roupa.pk])
        response = self.client.get(url_exclusao)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Roupa.objects.filter(pk=roupa.pk).exists())

        response = self.client.post(url_exclusao)
        self.assertRedirects(response, reverse("core:produtos_admin"))
        self.assertFalse(Roupa.objects.filter(pk=roupa.pk).exists())

    def test_formulario_reexibe_erros_sem_criar_produto_invalido(self):
        response = self.client.post(reverse("core:produto_criar"), {})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].is_bound)
        self.assertIn("nome", response.context["form"].errors)

        response = self.client.post(
            reverse("core:produto_criar"),
            self.dados_produto(
                tamanho=" ",
                categoria=" ",
                preco="0",
                estoque="-1",
            ),
        )

        self.assertEqual(response.status_code, 200)
        for field in ("tamanho", "categoria", "preco", "estoque"):
            self.assertIn(field, response.context["form"].errors)
        self.assertEqual(Roupa.objects.count(), 0)

    def test_cadastro_aceita_upload_de_imagem(self):
        imagem = BytesIO()
        Image.new("RGB", (2, 2), color="red").save(imagem, format="PNG")
        arquivo = SimpleUploadedFile(
            "blusa.png",
            imagem.getvalue(),
            content_type="image/png",
        )

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                dados = self.dados_produto()
                dados["imagem"] = arquivo
                response = self.client.post(
                    reverse("core:produto_criar"),
                    dados,
                )

                self.assertRedirects(response, reverse("core:produtos_admin"))
                roupa = Roupa.objects.get(nome="Blusa CRUD")
                self.assertTrue(roupa.imagem)
                self.assertTrue(roupa.imagem.storage.exists(roupa.imagem.name))
