from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.test import override_settings
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.urls import reverse
from PIL import Image

from .forms import CadastroForm, RoupaForm
from .models import ItemPedido, Pedido, Roupa
from . import views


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
        self.assertContains(response, "Informe um nome de usuário.")
        self.assertContains(response, "Informe seu nome.")
        self.assertContains(response, "Informe seu e-mail.")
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

    def test_login_com_credenciais_invalidas_nao_autentica(self):
        get_user_model().objects.create_user(
            username="cliente",
            password="UmaSenhaForte-2026",
        )

        response = self.client.post(
            reverse("core:login"),
            {"username": "cliente", "password": "senha-incorreta"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Por favor, entre com um nome de usuário")
        self.assertNotIn("_auth_user_id", self.client.session)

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

    def test_logout_por_get_nao_executa_alteracao(self):
        usuario = get_user_model().objects.create_user(
            username="cliente",
            password="UmaSenhaForte-2026",
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("core:logout"))

        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)


class CarrinhoEPedidosTests(TestCase):
    def setUp(self):
        self.cliente = get_user_model().objects.create_user(
            username="cliente",
            password="SenhaForte-2026",
        )
        self.roupa = Roupa.objects.create(
            nome="Roupa de Teste",
            descricao="Produto usado nos testes",
            tamanho="M",
            categoria="Blusas",
            preco=Decimal("79.90"),
            estoque=5,
        )
        self.blusa = Roupa.objects.create(
            nome="Blusa Azul",
            descricao="Blusa confortável",
            tamanho="M",
            categoria="Blusas",
            preco=Decimal("49.90"),
            estoque=4,
        )
        self.calca = Roupa.objects.create(
            nome="Calça Preta",
            tamanho="G",
            categoria="Calças",
            preco=Decimal("120.00"),
            estoque=2,
        )

    def definir_carrinho(self, carrinho):
        session = self.client.session
        session["carrinho"] = carrinho
        session.save()

    def _adicionar(self, produto, vezes=1):
        url = reverse("core:adicionar_carrinho", args=[produto.pk])
        for _ in range(vezes):
            self.client.post(url)

    def _dados_checkout(self):
        return {
            "nome_entrega": "Cliente de Teste",
            "telefone": "85999999999",
            "endereco_entrega": "Rua de Teste, 10",
        }

    def test_vitrines_consultam_roupas_ativas_do_banco(self):
        inativa = Roupa.objects.create(
            nome="Peça Inativa",
            tamanho="P",
            categoria="Blusas",
            preco=Decimal("10.00"),
            estoque=1,
            ativa=False,
        )

        for rota in ("home", "colecoes", "novidades"):
            response = self.client.get(reverse(f"core:{rota}"))
            self.assertContains(response, self.blusa.nome)
            self.assertNotContains(response, inativa.nome)

        response = self.client.get(
            reverse("core:produto", args=[self.blusa.pk])
        )
        self.assertContains(response, self.blusa.nome)
        response = self.client.get(
            reverse("core:produto", args=[inativa.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_operacoes_de_alteracao_do_carrinho_exigem_post(self):
        urls = (
            reverse("core:adicionar_carrinho", args=[self.blusa.pk]),
            reverse("core:atualizar_carrinho", args=[self.blusa.pk]),
            reverse("core:remover_carrinho", args=[self.blusa.pk]),
        )

        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 405)

    def test_adicionar_atualizar_e_remover_quantidades_do_carrinho(self):
        self._adicionar(self.blusa, vezes=2)
        carrinho = self.client.session["carrinho"]
        self.assertEqual(carrinho[str(self.blusa.pk)], 2)

        atualizar_url = reverse(
            "core:atualizar_carrinho",
            args=[self.blusa.pk],
        )
        self.client.post(atualizar_url, {"quantidade": "3"})
        response = self.client.get(reverse("core:carrinho"))
        self.assertContains(response, "149,70")

        self.client.post(atualizar_url, {"quantidade": "5"})
        self.assertEqual(
            self.client.session["carrinho"][str(self.blusa.pk)],
            3,
        )

        self.client.post(atualizar_url, {"quantidade": "0"})
        self.assertNotIn(str(self.blusa.pk), self.client.session["carrinho"])

    def test_imagem_maior_que_limite_e_rejeitada(self):
        arquivo = SimpleUploadedFile(
            "grande.png",
            b"x" * (5 * 1024 * 1024 + 1),
            content_type="image/png",
        )
        form = RoupaForm(
            data={
                "nome": "Produto",
                "descricao": "Descrição",
                "tamanho": "M",
                "categoria": "Blusas",
                "preco": "89.90",
                "estoque": "5",
                "ativa": "on",
            },
            files={"imagem": arquivo},
        )

        self.assertFalse(form.is_valid())
        self.assertIn("imagem", form.errors)

    def test_adicionar_impede_quantidade_maior_que_estoque(self):
        self._adicionar(self.calca, vezes=3)

        self.assertEqual(
            self.client.session["carrinho"][str(self.calca.pk)],
            2,
        )

    def test_produtos_inativos_nao_podem_ser_adicionados_ou_comprados(self):
        self._adicionar(self.blusa)
        self.blusa.ativa = False
        self.blusa.save()
        self.client.force_login(self.cliente)

        response = self.client.get(reverse("core:pagamento"))

        self.assertRedirects(response, reverse("core:carrinho"))
        self.assertEqual(Pedido.objects.count(), 0)
        self.blusa.ativa = True
        self.blusa.save()
        self.assertEqual(
            self.client.post(
                reverse("core:adicionar_carrinho", args=[self.blusa.pk])
            ).status_code,
            302,
        )

    def test_checkout_exige_login_e_nao_aceita_carrinho_vazio(self):
        response = self.client.get(reverse("core:pagamento"))
        self.assertRedirects(
            response,
            f"{reverse('core:login')}?next={reverse('core:pagamento')}",
        )

        self.client.force_login(self.cliente)
        response = self.client.post(
            reverse("core:pagamento"),
            self._dados_checkout(),
        )
        self.assertRedirects(response, reverse("core:colecoes"))
        self.assertEqual(Pedido.objects.count(), 0)

    def test_checkout_salva_pedido_itens_e_reduz_estoque(self):
        self._adicionar(self.blusa, vezes=2)
        self._adicionar(self.calca)
        self.client.force_login(self.cliente)

        response = self.client.post(
            reverse("core:pagamento"),
            self._dados_checkout(),
        )

        self.assertRedirects(response, reverse("core:pedido_confirmado"))
        pedido = Pedido.objects.get(cliente=self.cliente)
        self.assertEqual(pedido.nome_entrega, "Cliente de Teste")
        self.assertEqual(pedido.status, "confirmado")
        self.assertEqual(pedido.total, Decimal("219.80"))
        self.assertEqual(pedido.itens.count(), 2)

        item_blusa = pedido.itens.get(roupa=self.blusa)
        item_calca = pedido.itens.get(roupa=self.calca)
        self.assertEqual(item_blusa.quantidade, 2)
        self.assertEqual(item_blusa.preco_unitario, Decimal("49.90"))
        self.assertEqual(item_calca.quantidade, 1)

        self.blusa.refresh_from_db()
        self.calca.refresh_from_db()
        self.assertEqual(self.blusa.estoque, 2)
        self.assertEqual(self.calca.estoque, 1)
        self.assertEqual(self.client.session["carrinho"], {})

    def test_pedido_nao_e_criado_se_estoque_mudar_no_checkout(self):
        self._adicionar(self.blusa, vezes=2)
        self.client.force_login(self.cliente)
        obter_itens = views._itens_carrinho

        def obter_itens_com_estoque_alterado(request):
            itens, total = obter_itens(request)
            self.blusa.estoque = 1
            self.blusa.save()
            return itens, total

        with patch(
            "core.views._itens_carrinho",
            side_effect=obter_itens_com_estoque_alterado,
        ):
            response = self.client.post(
                reverse("core:pagamento"),
                self._dados_checkout(),
            )

        self.assertRedirects(response, reverse("core:carrinho"))
        self.assertEqual(Pedido.objects.count(), 0)
        self.assertEqual(ItemPedido.objects.count(), 0)
        self.blusa.refresh_from_db()
        self.assertEqual(self.blusa.estoque, 1)

    def test_checkout_invalido_nao_cria_pedido_nem_reduz_estoque(self):
        self._adicionar(self.blusa)
        self.client.force_login(self.cliente)

        response = self.client.post(reverse("core:pagamento"), {})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Pedido.objects.count(), 0)
        self.blusa.refresh_from_db()
        self.assertEqual(self.blusa.estoque, 4)

    def test_confirmacao_exibe_dados_persistidos_do_pedido(self):
        self._adicionar(self.blusa, vezes=2)
        self.client.force_login(self.cliente)
        self.client.post(
            reverse("core:pagamento"),
            self._dados_checkout(),
        )

        response = self.client.get(reverse("core:pedido_confirmado"))

        self.assertContains(response, "Cliente de Teste")
        self.assertContains(response, "Blusa Azul")
        self.assertContains(response, "99,80")
        self.assertContains(response, "Rua de Teste, 10")

    def test_cliente_nao_acessa_confirmacao_de_pedido_de_outro(self):
        outro_cliente = get_user_model().objects.create_user(
            username="outro",
            password="SenhaForte-2026",
        )
        pedido = Pedido.objects.create(
            cliente=outro_cliente,
            nome_entrega="Outra pessoa",
            telefone="85000000000",
            endereco_entrega="Outro endereço",
        )
        self.client.force_login(self.cliente)
        session = self.client.session
        session["ultimo_pedido_id"] = pedido.pk
        session.save()

        response = self.client.get(reverse("core:pedido_confirmado"))

        self.assertRedirects(response, reverse("core:carrinho"))
        self.assertEqual(Pedido.objects.count(), 1)
        self.assertEqual(ItemPedido.objects.count(), 0)
        self.roupa.refresh_from_db()
        self.assertEqual(self.roupa.estoque, 5)

    def test_produto_inativo_nao_pode_ser_adicionado_ao_carrinho(self):
        inativa = Roupa.objects.create(
            nome="Produto inativo",
            descricao="Peça indisponível.",
            tamanho="M",
            categoria="Blusas",
            preco="79.90",
            estoque=3,
            ativa=False,
        )

        response = self.client.post(
            reverse("core:adicionar_carrinho", args=[inativa.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.session.get("carrinho", {}), {})

    def test_produto_inexistente_nao_pode_ser_adicionado_ao_carrinho(self):
        response = self.client.post(
            reverse("core:adicionar_carrinho", args=[999999])
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.session.get("carrinho", {}), {})

    def test_atualizacao_rejeita_quantidade_invalida_e_zero(self):
        self.definir_carrinho({str(self.roupa.pk): 1})
        url = reverse("core:atualizar_carrinho", args=[self.roupa.pk])

        for quantidade in ("abc", "-2"):
            with self.subTest(quantidade=quantidade):
                response = self.client.post(url, {"quantidade": quantidade})
                self.assertRedirects(response, reverse("core:carrinho"))

        self.assertEqual(
            self.client.session["carrinho"],
            {str(self.roupa.pk): 1},
        )

    def test_produto_sem_estoque_nao_pode_ser_adicionado(self):
        self.roupa.estoque = 0
        self.roupa.save()

        response = self.client.post(
            reverse("core:adicionar_carrinho", args=[self.roupa.pk])
        )

        self.assertRedirects(response, reverse("core:carrinho"))
        self.assertEqual(Pedido.objects.count(), 0)
        self.assertEqual(ItemPedido.objects.count(), 0)
        self.roupa.refresh_from_db()
        self.assertEqual(self.roupa.estoque, 0)

    def test_protecao_csrf_rejeita_post_sem_token(self):
        from django.test import Client

        cliente_csrf = Client(enforce_csrf_checks=True)
        response = cliente_csrf.post(
            reverse("core:adicionar_carrinho", args=[self.roupa.pk])
        )

        self.assertEqual(response.status_code, 403)

    def test_registros_inexistentes_retorna_404(self):
        response = self.client.get(
            reverse("core:produto", args=[999999])
        )
        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            reverse("core:atualizar_carrinho", args=[999999]),
            {"quantidade": "1"},
        )
        self.assertEqual(response.status_code, 302)

    def test_formulario_checkout_rejeita_dados_incompletos(self):
        from .forms import CompraForm

        form = CompraForm(
            data={
                "nome_entrega": "   ",
                "telefone": "123",
                "endereco_entrega": "Rua",
                "forma_pagamento": "Pix",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("nome_entrega", form.errors)
        self.assertIn("telefone", form.errors)
        self.assertIn("endereco_entrega", form.errors)
