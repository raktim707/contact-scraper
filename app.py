from flask import Flask, request, jsonify
import requests
from bs4 import BeautifulSoup
import re
import urllib.parse

app = Flask(__name__)

def strip_html_tags(text):
    soup = BeautifulSoup(text, "html.parser")
    return soup.get_text(separator=" ", strip=True)

SOCIAL_DOMAINS = {
    "facebook": "facebook.com",
    "instagram": "instagram.com",
    "twitter": "twitter.com",
    "linkedin": "linkedin.com",
    "tiktok": "tiktok.com",
    "youtube": "youtube.com",
    "pinterest": "pinterest.com"
}

headers = {'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/png,image/svg+xml,*/*;q=0.8', 'User-Agent':'Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0'}

def extract_emails_and_wide_context(url, context_range=10):
    # Use BeautifulSoup to parse the HTML content
    headers = {'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/png,image/svg+xml,*/*;q=0.8', 'User-Agent':'Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0'}
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.content, 'html.parser')


    # Define a regex pattern for matching email addresses
    # Define a regex pattern for matching email addresses
    email_pattern = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')

    # Find all text in the HTML content
    text_elements = soup.find_all(string=True)

    emails_with_context = []
    found_emails = set()

    # Function to gather wide context around an element
    def gather_wide_context(index):
        context = []
        # Get previous elements within the range
        for i in range(max(0, index - context_range), index):
            context.append(text_elements[i].strip())

        # Get the element containing the email
        context.append(text_elements[index].strip())

        # Get next elements within the range
        for i in range(index + 1, min(len(text_elements), index + 1 + context_range)):
            context.append(text_elements[i].strip())

        return ' '.join(context).strip()

    # Loop through each text element
    for index, element in enumerate(text_elements):
        # Search for email addresses in the text element
        emails = email_pattern.findall(element)

        if emails:
            # Get wide context for the current text element
            context = gather_wide_context(index)
            my_plain_text_context = strip_html_tags(context)
            if (len(my_plain_text_context.strip()) < 2500):
                for email in emails:
                    if email not in found_emails:  # Check if email is unique
                        found_emails.add(email)

                        emails_with_context.append({
                            'email': email,
                            'context': my_plain_text_context.strip()
                        })

    # Loop through all email in text

    html_text = response.text
    matches = list(email_pattern.finditer(html_text))
    for match in matches:
        if match.group() not in found_emails:
            found_emails.add(match)
            start_index = match.start()
            end_index = match.end()

            # Get context before and after the email
            start_context = max(0, start_index - 1000)
            end_context = min(len(html_text), end_index + 1000)
            context = html_text[start_context:end_context]

            # Strip HTML tags from the context using BeautifulSoup
            plain_text_context = strip_html_tags(context)

            emails_with_context.append({
                'email': match.group(),
                'context': plain_text_context.strip()
            })

    return emails_with_context


'''def extract_social_emails_and_wide_context(url, context_range=10):
    headers = {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0'
    }
    resp = requests.get(url, headers=headers, timeout=10)
    soup = BeautifulSoup(resp.content, 'html.parser')
    for tag in soup(['script', 'style']):
        tag.decompose()

    # now only visible text nodes remain
    text_elements = [
        elem for elem in soup.find_all(string=True)
        if elem.parent.name not in ('head', 'title', 'meta', '[document]')
           and elem.strip()
    ]
    #text_elements = soup.find_all(string=True)
    email_pattern = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')

    phone_pattern = re.compile(
        r'(?:\+1[-.\s]?|1[-.\s]?)?'
        r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
    )
    found = set()

    found_phones = set()

    results = []

    # Gather social links once
    socials = {}
    for name, domain in SOCIAL_DOMAINS.items():
        link = soup.find('a', href=re.compile(rf'https?://(www\.)?{re.escape(domain)}'))
        socials[name] = link['href'].strip() if link else ""

    def gather_wide_context(idx):
        parts = []
        for i in range(max(0, idx - context_range), idx + context_range + 1):
            parts.append(text_elements[i].strip())
        return strip_html_tags(" ".join(parts))

    # 1) Inline text scan for emails
    for idx, elem in enumerate(text_elements):
        for email in email_pattern.findall(elem):
            if email not in found:
                found.add(email)
                ctx = gather_wide_context(idx)
                my_plain_text_context = strip_html_tags(ctx)
                results.append({
                    'email': email,
                     'phone': '',
                    'context': my_plain_text_context,
                    **socials
                })

        # Phones
        for phone in phone_pattern.findall(elem):
            normalized = re.sub(r'[\s\-\.\(\)]', '', phone)  # strip formatting
            if normalized not in found_phones:
                found_phones.add(normalized)
                results.append({
                    'email': '',
                    'phone': phone.strip(),
                    'context': gather_wide_context(idx),
                    **socials
                })

    # 2) Full‐HTML backup scan
    html = resp.text
    for match in email_pattern.finditer(html):
        email = match.group()
        if email not in found:
            found.add(email)
            start = max(0, match.start() - 1000)
            end   = min(len(html), match.end() + 1000)
            ctx = strip_html_tags(html[start:end])
            results.append({
                'email': email,
                'phone': '',
                'context': ctx,
                **socials
            })

    for match in phone_pattern.finditer(html):
        p = match.group()
        norm = re.sub(r'[\s\-\.\(\)]', '', p)
        if norm not in found_phones:
            found_phones.add(norm)
            start, end = match.start(), match.end()
            ctx = strip_html_tags(html[max(0, start-500):end+500])
            results.append({'email': '', 'phone': p.strip(), 'context': ctx, **socials})

    return results'''


def detect_blog_section(soup, base_url):

    for a in soup.find_all('a', href=True):
        href = a['href'].strip()
        text = a.get_text(strip=True).lower()
        if 'blog' in href.lower() or 'blog' in text:
            blog_url = urllib.parse.urljoin(base_url, href)
            return True, blog_url

    return False, None

def extract_social_emails_and_wide_context(url, context_range=10):
    resp = requests.get(url, headers=headers, timeout=10)
    soup = BeautifulSoup(resp.content, 'html.parser')

    # remove scripts/styles
    for tag in soup(['script', 'style']):
        tag.decompose()

    # visible text only
    text_elements = [
        t for t in soup.find_all(string=True)
        if t.parent.name not in ('head', 'title', 'meta', '[document]') and t.strip()
    ]

    email_pattern = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
    phone_pattern = re.compile(
        r'(?:\+1[-.\s]?|1[-.\s]?)?'      # country code
        r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'  # area+local
    )

    # grab socials once
    socials = {}
    for name, domain in SOCIAL_DOMAINS.items():
        a = soup.find('a', href=re.compile(rf'https?://(www\.)?{re.escape(domain)}'))
        socials[name] = a['href'].strip() if a else ""

    def gather_context(idx):
        parts = []
        for i in range(max(0, idx - context_range), idx + context_range + 1):
            parts.append(text_elements[i].strip())
        return strip_html_tags(" ".join(parts))

    contacts = {}  # key -> record

    # scan text nodes
    for idx, elem in enumerate(text_elements):
        # emails
        for e in email_pattern.findall(elem):
            key = f"email:{e.lower()}"
            if key not in contacts:
                contacts[key] = {
                    'email': e,
                    'phone': "",
                    'context': gather_context(idx)
                }
        '''# phones
                                for p in phone_pattern.findall(elem):
                                    norm = re.sub(r'[^\d]', '', p)  # digits only
                                    key = f"phone:{norm}"
                                    if key not in contacts:
                                        contacts[key] = {
                                            **socials,
                                            'email': "",
                                            'phone': p.strip(),
                                            'context': gather_context(idx)
                                        }'''

    # full-HTML backup scan (in case something got missed)
    html = resp.text
    for match in email_pattern.finditer(html):
        e = match.group()
        key = f"email:{e.lower()}"
        if key not in contacts:
            start, end = match.start(), match.end()
            ctx = strip_html_tags(html[max(0, start-500):end+500])
            contacts[key] = {'email': e, 'phone': "", 'context': ctx}


    has_blog, blog_url = detect_blog_section(soup, url)    

    '''for match in phone_pattern.finditer(html):
                    p = match.group()
                    norm = re.sub(r'[^\d]', '', p)
                    key = f"phone:{norm}"
                    if key not in contacts:
                        start, end = match.start(), match.end()
                        ctx = strip_html_tags(html[max(0, start-500):end+500])
                        contacts[key] = {**socials, 'email': "", 'phone': p.strip(), 'context': ctx}'''

    # return as list
    output = {'socials': socials, 'blog_url': blog_url, 'contacts': list(contacts.values())}
    return output


@app.route('/', methods=["GET"])
def index():
    return "hello world"

@app.route('/search-team', methods=['GET', 'POST'])
def find_emails():
    data = request.get_json()
    url = data['url']
    emails_with_context = extract_emails_and_wide_context(url)
    return {"data": emails_with_context}

@app.route('/search-social', methods=['GET', 'POST'])
def find_emails_social():
    data = request.get_json()
    url = data['url']
    emails_with_context = extract_social_emails_and_wide_context(url)
    return emails_with_context


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=True)