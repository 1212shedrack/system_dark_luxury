from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from .models import Product


@receiver(post_delete, sender=Product)
def delete_image_on_product_delete(sender, instance, **kwargs):
    if instance.image:
        instance.image.delete(save=False)


@receiver(pre_save, sender=Product)
def delete_old_image_on_product_update(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        old = Product.objects.get(pk=instance.pk)
    except Product.DoesNotExist:
        return
    if old.image:
        instance._old_product_image = old.image


@receiver(post_save, sender=Product)
def delete_replaced_image_after_save(sender, instance, **kwargs):
    old_image = getattr(instance, '_old_product_image', None)
    if not old_image or str(old_image) == str(instance.image):
        return
    old_image.delete(save=False)
