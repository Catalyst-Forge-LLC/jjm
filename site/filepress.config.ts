import { defineFilepressConfig } from 'getfilepress';

const github = 'https://github.com/Catalyst-Forge-LLC/jjm';

export default defineFilepressConfig({
	title: 'JJM',
	description: "Use a small model for everyday decisions. Bring in a larger one when needed. See how much time you save and which answers change.",
	tagline: 'Just Judgment Machine',
	lede: "Every model wants to answer your question. JJM helps you decide which model should.",
	url: 'https://jjm.dev',
	author: 'Catalyst Forge LLC',
	logo: '/wordmark.svg',
	ogImage: '/og.png',
	homePage: 'about',
	nav: [
		{ label: 'Home', href: '/' },
		{ label: 'How it works', href: '/routing' },
		{ label: 'Timing', href: '/news' },
		{ label: 'Studies', href: '/routing-benchmark' },
		{ label: 'GitHub', href: github, icon: 'github' }
	],
	footerLinks: [
		{ label: 'See the rest of the Catalyst Forge shelf.', href: 'https://catalystforge.com/tools/' },
		{ label: 'GitHub', href: github, icon: 'github' }
	]
});
