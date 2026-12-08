from decimal import Decimal

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Roupa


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


class CompraForm(forms.Form):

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


class RoupaForm(forms.ModelForm):
    tamanho = forms.CharField(max_length=20, label="Tamanho")
    categoria = forms.CharField(max_length=60, label="Categoria")
    preco = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=9,
        decimal_places=2,
        label="Preço",
        widget=forms.NumberInput(attrs={"min": "0.01", "step": "0.01"}),
    )
    estoque = forms.IntegerField(
        min_value=0,
        label="Estoque",
        widget=forms.NumberInput(attrs={"min": "0", "step": "1"}),
    )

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
            "imagem": "Imagem do produto",
            "ativa": "Produto ativo",
        }
        widgets = {
            "nome": forms.TextInput(),
            "descricao": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if not isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-input"

    def clean_tamanho(self):
        tamanho = self.cleaned_data["tamanho"].strip()
        if not tamanho:
            raise forms.ValidationError("Informe o tamanho do produto.")
        return tamanho

    def clean_categoria(self):
        categoria = self.cleaned_data["categoria"].strip()
        if not categoria:
            raise forms.ValidationError("Informe a categoria do produto.")
        return categoria