from django.urls import path

from .views import (
    ClienteLoginView,
    cadastro,
    home,
    produto,
    produto_criar,
    produto_editar,
    produto_excluir,
    produtos_admin,
    colecoes,
    novidades,
    contato,
    adicionar_carrinho,
    carrinho,
    atualizar_carrinho,
    remover_carrinho,
    pagamento,
    pedido_confirmado,
    sair,
)

app_name = "core"

urlpatterns = [

    path("", home, name="home"),

    path("colecoes/", colecoes, name="colecoes"),

    path("novidades/", novidades, name="novidades"),

    path("contato/", contato, name="contato"),

    path("produto/<int:produto_id>/", produto, name="produto"),

    path("produtos/gerenciar/", produtos_admin, name="produtos_admin"),

    path("produtos/adicionar/", produto_criar, name="produto_criar"),

    path(
        "produtos/<int:produto_id>/editar/",
        produto_editar,
        name="produto_editar",
    ),

    path(
        "produtos/<int:produto_id>/excluir/",
        produto_excluir,
        name="produto_excluir",
    ),

    path("carrinho/", carrinho, name="carrinho"),

    path(
        "carrinho/adicionar/<int:produto_id>/",
        adicionar_carrinho,
        name="adicionar_carrinho"
    ),

    path(
        "carrinho/atualizar/<int:produto_id>/",
        atualizar_carrinho,
        name="atualizar_carrinho"
    ),

    path(
        "carrinho/remover/<int:produto_id>/",
        remover_carrinho,
        name="remover_carrinho"
    ),

    path("pagamento/", pagamento, name="pagamento"),

    path(
        "pedido/confirmado/<int:pedido_id>/",
        pedido_confirmado,
        name="pedido_confirmado"
    ),
    path(
        "pedido/confirmado/",
        pedido_confirmado,
        name="pedido_confirmado",
    ),

    path("conta/entrar/", ClienteLoginView.as_view(), name="login"),

    path("conta/cadastrar/", cadastro, name="cadastro"),

    path("conta/sair/", sair, name="logout"),
]