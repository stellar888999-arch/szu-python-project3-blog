from django import forms

from .models import BlogPost


class BlogPostForm(forms.ModelForm):
    """ModelForm for creating and editing a BlogPost."""

    class Meta:
        model = BlogPost
        fields = ['title', 'text']
        labels = {
            'title': 'Title',
            'text': 'Content',
        }
        widgets = {
            'title': forms.TextInput(
                attrs={
                    'placeholder': 'Enter a clear, concise post title...',
                    'maxlength': 200,
                    'autocomplete': 'off',
                }
            ),
            'text': forms.Textarea(
                attrs={
                    'rows': 8,
                    'placeholder': 'Write your blog post here...',
                }
            ),
        }

    def clean_title(self):
        title = self.cleaned_data.get('title', '').strip()
        if not title:
            raise forms.ValidationError('Post title cannot be blank or whitespace only.')
        return title

    def clean_text(self):
        text = self.cleaned_data.get('text', '').strip()
        if not text:
            raise forms.ValidationError('Post content cannot be blank or whitespace only.')
        return text
