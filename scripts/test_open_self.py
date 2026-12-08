"""Product terms and rebuild safety: price, seller, CTA and mandatory rights."""
from html.parser import HTMLParser
from pathlib import Path
import json
import unittest
from open_self_site import read_config,valid_inn,course,offer,privacy,page,schema_nodes

ROOT=Path(__file__).resolve().parents[1]


class Elements(HTMLParser):
    def __init__(self):super().__init__();self.anchors=[];self.current=None;self.all_text=[];self.ids=[];self.resources=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get('id'):self.ids.append(a['id'])
        if tag=='a':self.current={'href':a.get('href',''),'text':''}
        if tag in ('script','img','iframe') and a.get('src'):self.resources.append(a['src'])
    def handle_data(self,text):
        self.all_text.append(text)
        if self.current is not None:self.current['text']+=text
    def handle_endtag(self,tag):
        if tag=='a' and self.current is not None:self.anchors.append(self.current);self.current=None


class OpenSelf(unittest.TestCase):
    def setUp(self):self.c=read_config()
    def test_confirmed_merchant_identity(self):
        self.assertTrue(valid_inn(self.c['seller']['taxId']))
        self.assertEqual(self.c['seller']['taxId'],'772388243221')
        self.assertEqual(self.c['seller']['name'],'Царев Андрей Викторович')
        self.assertFalse(valid_inn('772388243211'))
    def test_price_duration_and_no_autorenew(self):
        p=self.c['product'];self.assertEqual(p['price'],558);self.assertEqual(p['durationDays'],30)
        self.assertFalse(p['autoRenew']);self.assertEqual(p['currency'],'RUB')
        for text in (course(self.c),offer(self.c)):
            self.assertIn('558',text);self.assertIn('30 календарных дней',text)
    def test_every_published_day_and_result_is_present(self):
        result=course(self.c);self.assertEqual(len(self.c['days']),30)
        for title,outcome in self.c['days']:
            self.assertIn(title,result);self.assertIn(outcome.replace('«','«'),result)
        self.assertEqual(result.count('class="os-day-no"'),30)
    def test_purchase_cta_goes_to_the_requested_bot(self):
        parser=Elements();parser.feed(course(self.c))
        purchase=[a for a in parser.anchors if 'Купить' in a['text']]
        self.assertEqual(len(purchase),1)
        self.assertEqual(purchase[0]['href'],'https://t.me/open_self_advent_bot')
        self.assertEqual(self.c['product']['paymentMode'],'telegram')
    def test_public_details_on_every_product_document(self):
        for body in (course(self.c),offer(self.c),privacy(self.c)):
            for value in ('772388243221','Царев Андрей Викторович','tsarev@phystech.edu','+79175492709','https://t.me/tsarev2709','Москва'):
                self.assertIn(value,body)
    def test_refund_right_is_not_replaced_by_discretion(self):
        body=offer(self.c)
        for phrase in ('в любое время','не требуется отдельное разрешение','возвращается вся','документально подтверждённых','не учитывается одновременно','18 рублей 60 копеек','не означают оказания всех 30 этапов','10 календарных дней'):
            self.assertIn(phrase,body)
        self.assertNotIn('возврат не производится',body)
        self.assertIn('не ограничивают эти права',body)
    def test_sensitive_source_document_is_not_published(self):
        body=course(self.c)+offer(self.c)+privacy(self.c)
        for private in ('27.09.1995','16633612','ИНН.pdf','libfile_'):
            self.assertNotIn(private,body)
    def test_expiry_pause_and_activation_are_explained(self):
        body=offer(self.c)
        self.assertIn('момент активации',body);self.assertIn('не замораживают',body)
        self.assertIn('не позднее 24 часов',body);self.assertIn('восстанавливает соответствующее время',body)
    def test_local_assets_and_unique_identifiers(self):
        parser=Elements();parser.feed(course(self.c))
        self.assertEqual(len(parser.ids),len(set(parser.ids)))
        self.assertTrue(all(not r.startswith('http') for r in parser.resources))
    def test_payment_schema_matches_visible_price(self):
        nodes=schema_nodes('https://andreytsarev.ru','open-self/index.html')
        self.assertEqual(nodes[0]['offers']['price'],'558');self.assertEqual(nodes[0]['offers']['priceCurrency'],'RUB')
        self.assertEqual(nodes[0]['provider']['taxID'],'772388243221')
    def test_nested_documents_keep_correct_local_asset_paths(self):
        header='<header class="site-header"><a href="./">Главная</a><a href="#contact">Контакты</a></header>'
        footer='<footer class="footer"><a href="./blog/">Блог</a></footer>'
        built=page(offer(self.c),'Оферта','Условия','open-self/offer/',header,footer,True)
        self.assertIn('href="../../assets/site.css"',built)
        self.assertIn('href="../../blog/"',built)
        self.assertIn('href="../../#contact"',built)
    def test_built_pages_and_offer_survive_generator(self):
        for relative in ('open-self/index.html','open-self/offer/index.html','open-self/privacy/index.html'):
            text=(ROOT/'site'/relative).read_text(encoding='utf8')
            self.assertIn('772388243221',text);self.assertIn('application/ld+json',text)


if __name__=='__main__':unittest.main()
