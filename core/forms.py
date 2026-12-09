from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Roupa


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": (
            "Por favor, entre com um nome de usuário e senha corretos. "
            "Ambos os campos diferenciam maiúsculas de minúsculas."
        ),
        "inactive": "Esta conta está inativa.",
    }


class CadastroForm(UserCreationForm):

    email = forms.EmailField(
        required=True,
        label="E-mail"
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["first_name"].required = True

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-input"

    class Meta:
        model = User

        fields = (
            "username",
            "first_name",
            "email",
            "password1",
            "password2"
        )

        labels = {
            "username": "Nome de usuário",
            "first_name": "Seu nome"
        }

        help_texts = {
            "username": "",
            "password1": "",
            "password2": ""
        }


class RoupaForm(forms.ModelForm):
    class Meta:
        model = Roupa
        fields = (
            "nome",
            "descricao",
            "tamanho",
            "categoria",
            "preco",
            "estoque",
            "imagem",
            "ativa",
        )
        labels = {
            "nome": "Nome do produto",
            "descricao": "Descrição",
            "tamanho": "Tamanho",
            "categoria": "Categoria",
            "preco": "Preço",
            "estoque": "Estoque",
            "imagem": "Imagem do produto",
            "ativa": "Produto ativo",
        }
        widgets = {
            "descricao": forms.Textarea(attrs={"rows": 4}),
            "imagem": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-input"

    def clean_nome(self):
        return self._clean_text_field("nome")

    def clean_tamanho(self):
        return self._clean_text_field("tamanho")

    def clean_categoria(self):
        return self._clean_text_field("categoria")

    def _clean_text_field(self, field_name):
        value = self.cleaned_data[field_name].strip()
        if not value:
            raise forms.ValidationError("Este campo não pode ficar vazio.")
        return value


class CompraForm(forms.Form):
    FORMA_PAGAMENTO_CHOICES = (
        ("Pix", "Pix"),
        ("Cartão na entrega", "Cartão na entrega"),
        ("Dinheiro na entrega", "Dinheiro na entrega"),
    )

    nome_entrega = forms.CharField(
        max_length=120,
        label="Nome completo",
        widget=forms.TextInput(
            attrs={"class": "form-input"}
        )
    )

    telefone = forms.CharField(
        max_length=25,
        label="Telefone",
        widget=forms.TextInput(
            attrs={"class": "form-input"}
        )
    )

    endereco_entrega = forms.CharField(
        label="Endereço para entrega",
        widget=forms.Textarea(
            attrs={
                "class": "form-input",
                "rows": 3
            }
        )
    )

    forma_pagamento = forms.ChoiceField(
        choices=FORMA_PAGAMENTO_CHOICES,
        label="Forma de pagamento",
        widget=forms.Select(attrs={"class": "form-input"}),
    )